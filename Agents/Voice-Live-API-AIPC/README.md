# Voice Live API for AIPC: Azure Realtime Voice with 24 Local Windows Tools

[![Python 3.11-3.13](https://img.shields.io/badge/python-3.11--3.13-3776AB.svg)](#steps)
[![Windows 10/11](https://img.shields.io/badge/platform-Windows%2010%2F11-0078D4.svg)](#purpose)
[![Azure Voice Live](https://img.shields.io/badge/Azure-Voice%20Live-0078D4.svg)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-63%20pytest-0078D4.svg)](docs/TESTING.md)
[![CI](https://github.com/david-xinyuwei/david-share/actions/workflows/voice-live-aipc-ci.yml/badge.svg?branch=master)](https://github.com/david-xinyuwei/david-share/actions/workflows/voice-live-aipc-ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-107C10.svg)](LICENSE)

Author: Xinyu Wei · [中文](README-CN.md) · [Customer start here](CUSTOMER-START-HERE.md) · [Source](https://github.com/david-xinyuwei/david-share/tree/master/Agents/Voice-Live-API-AIPC)

## Purpose

A desktop voice agent needs low-latency cloud speech coordination while keeping real device control, camera capture, and email delivery observable and fail-closed on the user's own PC. Microsoft defines Voice Live as: **"a solution that enables low-latency, high-quality speech-to-speech interactions for voice agents."** It unifies speech recognition, generative AI, and text-to-speech behind one interface (source: [Voice Live API Overview](https://learn.microsoft.com/azure/ai-services/speech-service/voice-live), accessed 2026-12-09). This repository is an executable Windows AIPC application that pairs the **Azure Voice Live API** with 24 default local tools so voice coordination runs in Azure while every device action runs on Windows and stays visible locally. The user can explicitly select the assistant's response language, and that choice persists until explicitly changed. The repository validates five concrete questions:

1. Does Azure Voice Live accept the configured `gpt-realtime` session contract (`gpt-4o-transcribe`, multilingual Semantic VAD, noise suppression, server-reference echo cancellation) and all 24 default local tool schemas on a Microsoft Foundry resource?
2. Do camera perception, allowlisted Microsoft Graph email delivery, Windows volume control, and desktop wallpaper updates complete end to end on a Windows AIPC without mock fallbacks?
3. Do the six live information and search tools pass against real external providers (IANA tzdata, Open-Meteo, market quotes, RSS, and WebIQ), including explicit fallbacks when an upstream source fails?
4. Do offline contract and security tests enforce code-level confirmation, recipient allowlists, SSRF redirect pinning, Graph token-cache Windows ACLs, and log redaction?
5. Does the PyInstaller Windows onedir build (`VoiceLiveAgent-dir.spec`) pass its non-mutating self-check without bundled credentials?

The measured answers are under [Results](#results). Connection modes, call paths, architecture, executable assets, and the 24-tool surface are under [Technology stack and architecture](#technology-stack-and-architecture). To install, test, and run the application on Windows, follow the [Steps](#steps). Detailed verification scope is in [docs/TESTING.md](docs/TESTING.md), Microsoft Graph mail configuration in [docs/GRAPH-MAIL-SETUP.md](docs/GRAPH-MAIL-SETUP.md), and delivery boundaries in [docs/DELIVERY-CONTRACT.md](docs/DELIVERY-CONTRACT.md).

<img src="images/voice-live-aipc-architecture.svg" width="900" alt="Architecture of the application in three bands: the Windows AIPC with the Tkinter and PyAudio app, the agent core, the 24 registered local tools, the Windows APIs and a one-time confirmation boundary; Azure voice orchestration with the Azure Voice Live WebSocket as the default validated path and Azure OpenAI Realtime and a Foundry Agent as optional paths; and the tool-owned external services WebIQ Web Search, Microsoft Graph API, Azure OpenAI chat and image, and Open-Meteo, RSS and market APIs.">

What the figure shows: where each part of the application runs. The left band is the Windows AIPC, the local execution boundary: the Tkinter and PyAudio app (UI, PCM16 audio, camera), the agent core, the 24 registered local tools and the Windows APIs they call (Core Audio, WMI/CIM, PowrProf, Win32, OpenCV); before a protected side effect, the one-time confirmation boundary requires a later user turn with unchanged arguments. In the Azure voice orchestration band, the solid blue path, the default and validated one, runs from the app through the Azure Voice Live WebSocket (`gpt-realtime`, neural voice, `gpt-4o-transcribe`, Semantic VAD) to the local tools, and the dashed purple paths run from the agent core to the optional Azure OpenAI Realtime and Foundry Agent modes. The band of tool-owned external services holds WebIQ Web Search and the Microsoft Graph API (MSAL delegated `Mail.Send`), which the green tool paths reach, plus Azure OpenAI chat and image, and Open-Meteo, RSS and market APIs. It is an original explanatory diagram.

Four things to know before you start:

- **Validation date and versions:** live service validation was captured on 23 August 2026 on Windows 11 with Python `3.11.9`, `azure-ai-voicelive==1.3.0`, `gpt-realtime` deployment version `2025-08-28`, and API version `2026-04-10`; release `1.1.0` and the packaged executable self-check were captured on 26 August 2026 with `pyinstaller==6.22.0`.
- **No mock fallback and No production certification:** production tools never replace unavailable services with static data or synthetic success, and the committed evidence records a bounded demo validation rather than an SLA, security certification, model-quality benchmark, or universal hardware guarantee.
- **Explicit language selection vs UI chrome:** an explicit request such as “Please speak English” keeps assistant speech, model-authored progress, confirmation questions, and error explanations in English until changed. The current Tkinter chrome and deterministic tool-card labels remain Chinese-first and do not dynamically localize.
- **Real side effects and local credentials:** high-impact actions require a separate later-turn confirmation bound to unchanged arguments (`120` seconds TTL), a confirmed `send_email` transmits real email, device tools are Windows-only, and `.env`, MSAL caches, endpoints, accounts, and raw logs stay outside Git.

### What is real and what you bring

This repository is an executable Windows application, not a UI-only simulation.

| Surface | This repository actually does | You provide |
|---|---|---|
| Realtime voice | Opens a real Voice Live WebSocket, streams PCM16 audio, configures multilingual semantic VAD, deep noise suppression, server-reference echo cancellation, `gpt-realtime`, an Azure neural voice, and persistent user-selected response language | A Microsoft Foundry resource, supported region, endpoint, and either Entra access or an API key |
| Function calling | Publishes 24 default tool schemas and executes the selected tool on the local PC; high-impact actions require a later one-time confirmation bound to the exact arguments | Consent to local side effects and any optional provider credentials |
| AIPC device control | Reads/sets volume, launches allowlisted apps, changes timezone, brightness, power mode, display/sleep/hibernate timeouts, and wallpaper using Windows APIs | Windows 10/11 and compatible hardware |
| Camera perception | Captures the current local camera frame and sends it to a caller-configured multimodal model only after an explicit camera/vision request | Camera permission and an Azure OpenAI chat deployment |
| Live information | Calls Open-Meteo, market quote providers, RSS feeds, and WebIQ; provider failure is explicit | WebIQ key for search-driven features |
| Email delivery | Sends through Microsoft Graph by default, or SMTP when explicitly selected; recipient allowlisting, message-size limits, and a later exact-action confirmation are enforced before transport | A public-client app or SMTP credentials, plus a recipient allowlist |
| CI and fixtures | Validates schemas, refusal paths, source contracts, README/evidence consistency, and absence of fake runtime paths (`test-fixture` scope in `scenario-manifest.json`) | No cloud credentials and no device access |

#### Important boundaries

- **No mock fallback:** production tools do not replace unavailable services with static data or synthetic success.
- **The user selects the assistant language:** an explicit request such as “Please speak English” switches assistant speech, model-authored progress, confirmation questions, and error explanations to English until the user explicitly requests another language. Quoted or practiced foreign-language text alone does not switch it. Chinese is the default only before any language is selected. The current Tkinter chrome and deterministic tool-card labels remain Chinese-first and do not dynamically localize.
- **High-impact actions require two turns:** mail, camera open/capture, timezone, power, wallpaper, and image generation return a one-time token first. Only one protected action may be pending; a competing action is rejected. Only a later explicit confirmation of unchanged arguments can execute it; replay, expiry, cancellation, and changed arguments fail closed.
- **Email is a real side effect:** unlike a draft-only workflow, a confirmed `send_email` call transmits mail after recipient and size validation.
- **Windows-only device tools:** CI validates their contracts but does not claim that it moved a real slider, camera, or power setting.
- **No production certification:** the committed evidence is a sanitized record of a bounded demo validation, not an SLA, security certification, model-quality benchmark, or universal hardware guarantee.
- **Credentials remain local:** `.env`, MSAL caches, account identifiers, endpoints, subscriptions, tenants, and raw logs are excluded from Git.

## Results

Five results, in the order of the work:

1. [Voice Live accepts the session contract and all 24 default tools](#result-1-voice-live-accepts-the-session-contract-and-all-24-default-tools): `session.updated` returned on `gpt-realtime` version `2025-08-28` (API `2026-04-10`) with 24 registered and 24 accepted tools.
2. [Four Windows AIPC scenarios complete end to end with privacy-safe screenshots](#result-2-four-windows-aipc-scenarios-complete-end-to-end-with-privacy-safe-screenshots): camera vision identified 200-tablet multivitamin supplements, Microsoft Graph delivered 4 retailer links, system volume read back 47%, and wallpaper search applied the blue-sky background.
3. [Six live external-provider smoke checks pass without mock fallbacks](#result-3-six-live-external-provider-smoke-checks-pass-without-mock-fallbacks): 6/6 tools passed on 23 August 2026, including Tencent Stock Quote fallback after Yahoo HTTP 403 and WebIQ fallback after RSS timeouts.
4. [Offline contract and security tests enforce confirmation, allowlists, SSRF, ACL, and redaction](#result-4-offline-contract-and-security-tests-enforce-confirmation-allowlists-ssrf-acl-and-redaction): 63 offline pytest checks pass locally, covering 120-second one-time tokens, 200-character and 256 KiB mail bounds, and a 5-redirect HTTPS SSRF limit.
5. [The PyInstaller Windows onedir build passes its non-mutating self-check](#result-5-the-pyinstaller-windows-onedir-build-passes-its-non-mutating-self-check): 17 checks passed and 0 failed with empty side effects on the 16,099,606 bytes `VoiceLiveAgent.exe` built on 26 August 2026.

Where they come from: results 1 and 3 come from the bounded Windows 11 live validation captured on 23 August 2026 in [evidence/live-validation.json](evidence/live-validation.json). Result 2 comes from one continuous recorded Windows AIPC run summarized in [evidence/scenario-screenshots.json](evidence/scenario-screenshots.json). Result 4 comes from the deterministic test suite and pre-delivery scripts documented in [docs/TESTING.md](docs/TESTING.md) and classified in [scenario-manifest.json](scenario-manifest.json). Result 5 comes from the 26 August 2026 single-build package check recorded in [evidence/publication-validation.json](evidence/publication-validation.json). Evidence scope and redaction lineage are detailed in [evidence/README.md](evidence/README.md) and [docs/DELIVERY-CONTRACT.md](docs/DELIVERY-CONTRACT.md); raw logs and private recordings are not published.

### Result 1: Voice Live accepts the session contract and all 24 default tools

The public [evidence summary](evidence/live-validation.json) is derived from the 23 August 2026 Windows 11 run with resource identifiers removed.

| Check | Observed result | Evidence boundary |
|---|---|---|
| Voice Live connection | WebSocket established; `session.updated` received | One configured Microsoft Foundry resource |
| Tool acceptance | 24 registered and 24 accepted by the service | Default configuration; image generation disabled |
| Session contract | `gpt-realtime`, `gpt-4o-transcribe`, multilingual semantic VAD | Exact SDK/configuration recorded in evidence |
| Deployment metadata | Model version `2025-08-28` | Sanitized Azure Resource Manager deployment metadata; resource identifiers removed |
| External smoke | Time, weather, stock, news, WebIQ search, and wallpaper-image lookup: 6/6 PASS | Provider availability at capture time only |
| Market fallback | Tencent quote path returned a real quote after Yahoo HTTP 403 | Provider-specific fallback, not a market-data SLA |
| News fallback | WebIQ returned real source pages after RSS connection timeouts | Search results do not guarantee publication timestamps |
| Publication package self-check | 17 checks passed, 0 failed | [Single-build package evidence](evidence/publication-validation.json); artifact is not published |

The repository does not publish raw logs because they can contain endpoints, account identifiers, local paths, camera artifacts, or message content. CI instead recomputes deterministic contracts from the committed tree. See [evidence/README.md](evidence/README.md) for live-run and publication-package lineage and scope.

### Result 2: Four Windows AIPC scenarios complete end to end with privacy-safe screenshots

No video is published. These four screenshots come from one continuous Windows run and use per-scenario cropping or opaque pixel replacement. They contain no human face or profile avatar, email or account identifier, desktop icon/folder/filename, or local path. [View the screenshot evidence manifest](evidence/scenario-screenshots.json).

| Scenario | User request | Executed path | Observed result |
|---|---|---|---|
| Medication/supplement recognition | "Can you see what I'm holding in my hand?" | `open_camera` → `identify_object_with_camera` | The recorded response identified Centrum Men multivitamin supplements labeled as 200 tablets |
| Email receipt | "Please send me the purchase link to my email." | `search_where_to_buy` → protected `send_email` through Microsoft Graph | New Outlook displayed `Purchase Links for Centrum Men Multivitamin 200 Tablets` with four retailer links |
| System volume | "Please also set the sound volume to half of now." | `get_system_volume` → `set_system_volume` | The Windows readback and assistant response reported `47%` |
| Desktop wallpaper | "Search for a blue-sky picture and change it to my wallpaper." | WebIQ image search → protected `set_desktop_wallpaper` | The desktop changed to the blue-sky image and the tool completed successfully |

#### Medication/supplement recognition

![Medication recognition result with the complete camera and person column removed](images/scenario-medication-recognition.png)

*The entire camera/person column is excluded. The screenshot proves the recorded visual-tool response, not medical correctness, product safety, or purchase suitability.*

#### Email receipt

![Received purchase-links email with sender and account identity removed](images/scenario-email-delivery.png)

*Only the received subject and message body remain. Sender, recipient, account, date, and avatar pixels are permanently replaced. This is one observed inbox receipt, not an email-delivery SLA.*

#### System volume

![Volume result showing the 47 percent readback and completed tool calls](images/scenario-volume-control.png)

*The application shows the `get_system_volume` and `set_system_volume` calls plus the `47%` result. The Windows taskbar is excluded.*

#### Desktop wallpaper

![Blue-sky wallpaper result with desktop metadata and local path removed](images/scenario-wallpaper-change.png)

*All desktop icons, folders, filenames, and the tool's local image path are excluded or permanently replaced. The remaining frame shows the successful tool card and the applied blue-sky background.*

### Result 3: Six live external-provider smoke checks pass without mock fallbacks

On 23 August 2026, `scripts/smoke_tools.py` ran six non-device tool checks recorded in [evidence/live-validation.json](evidence/live-validation.json): `get_current_time` (IANA tzdata), `get_weather` (Open-Meteo), `get_stock_quote` (Tencent Stock Quote fallback after Yahoo HTTP `403`), `get_news_headlines` (WebIQ fallback after RSS connection timeout), `web_search` (WebIQ), and `search_wallpaper_image` (WebIQ plus HTTPS image download). All `6/6` passed. These results prove provider responses at capture time only; third-party providers can rate-limit or fail independently, and failures stay explicit.

### Result 4: Offline contract and security tests enforce confirmation, allowlists, SSRF, ACL, and redaction

Running `scripts/pre_delivery_check.py` executes four deterministic gate scripts (`audit_public_content.py`, `demo_code_validator.py`, `validate_evidence.py`, `validate_readmes.py`) followed by 63 offline `pytest` cases under `tests/`. The suite verifies that all 8 protected actions require a separate affirmative later turn bound to the exact argument digest (120 s TTL, single pending action), mail payloads stay within 200 subject characters, 100,000 body characters, and 256 KiB UTF-8, wallpaper downloads enforce a 5-redirect SSRF limit with pinned TLS IP connections, MSAL caches enforce non-inherited Windows SDDL DACLs restricted to current SID and `SYSTEM`, system binaries resolve from `%SystemRoot%`, and UI events and logs redact payloads and transcripts. See [docs/TESTING.md](docs/TESTING.md) for the full module-by-module breakdown.

### Result 5: The PyInstaller Windows onedir build passes its non-mutating self-check

On 26 August 2026, `PyInstaller --noconfirm --clean VoiceLiveAgent-dir.spec` built `dist/VoiceLiveAgent/VoiceLiveAgent.exe` (16,099,606 bytes) on Windows with Python `3.11.9` and `pyinstaller==6.22.0`. Running `VoiceLiveAgent.exe --self-check` passed 17 checks with 0 failures (`SELF_CHECK=PASS`) and `side_effects: []`, recorded in [evidence/publication-validation.json](evidence/publication-validation.json). The executable is not published in Git, and the recorded package hash covers that single build rather than guaranteeing bit-for-bit reproducible binaries across machines.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline gates and the 63 pytest tests (step 1) | Your Windows PC; CI runs them on GitHub-hosted `windows-latest` with Python 3.11, 3.12 and 3.13 | not recorded | no Azure charge: no Azure call |
| Voice Live session with 24 tools accepted (Result 1, step 3), 23 August 2026 | Windows 11 PC with Python 3.11.9, connected to Azure Voice Live on one Microsoft Foundry resource (`gpt-realtime` version `2025-08-28`); region not recorded | not recorded | not recorded: no Azure VM, and no Voice Live usage or price is recorded |
| Six external-provider smoke checks, `scripts/smoke_tools.py` (Result 3, step 3), 23 August 2026 | Windows 11 PC with Python 3.11.9; providers IANA tzdata, Open-Meteo, Tencent Stock Quote (the fallback after Yahoo HTTP 403) and WebIQ (including the fallback after RSS timeouts) | not recorded | not recorded: no Azure VM, and no WebIQ usage or price is recorded |
| Four GUI scenarios in one recorded run (Result 2, step 4) | Windows AIPC, calling Azure Voice Live, an Azure OpenAI chat deployment for the camera frame, Microsoft Graph and WebIQ | not recorded for the run; on the volume screenshot `get_system_volume` took 0.12 s and `set_system_volume` 0.33 s | not recorded: no Azure VM, and no Voice Live, Azure OpenAI or WebIQ usage or price is recorded |
| PyInstaller onedir build and `--self-check` (Result 5, step 6), 26 August 2026 | Windows PC recorded as `Windows-10-10.0.26200-SP0`, Python 3.11.9, `pyinstaller==6.22.0` | not recorded | no Azure charge: local build, and the self-check makes no live call |

Where these come from: the date, machine and versions of the live session and of the smoke checks come from [evidence/live-validation.json](evidence/live-validation.json); the scenario run comes from [evidence/scenario-screenshots.json](evidence/scenario-screenshots.json), and its two tool-call times from the tool cards in [images/scenario-volume-control.png](images/scenario-volume-control.png); the package build comes from [evidence/publication-validation.json](evidence/publication-validation.json); the offline tests and the CI matrix come from [docs/TESTING.md](docs/TESTING.md). None of these files records how long a stage took, an Azure region, Voice Live, Azure OpenAI or WebIQ usage, or a price. The application runs on your own Windows PC and no stage uses an Azure VM, so no VM list price applies and no row has a computed cost; Voice Live, Azure OpenAI and WebIQ usage is not included.

## Technology stack and architecture

### Product walkthrough

![Voice Live API for AIPC application](images/voice-live-aipc-ui.png)

*Real Windows application window captured from the sealed runtime. The screen exposes no endpoint, account, tenant, subscription, local path, or credential.*

The workspace keeps the conversation, voice state, camera preview, and live tool cards visible together. The dropdown exposes three connection modes:

| UI mode | Service path | Intended use |
|---|---|---|
| `voicelive` | Voice Live model connection | Default and fully validated path: `gpt-realtime` + Azure neural voice + Voice Live enhancements |
| `voicelive-agent` | Voice Live connected to a Foundry Agent | Optional centrally managed persona/tool-definition path; local code still executes device tools |
| `realtime` | Azure OpenAI Realtime `/openai/v1/realtime` | Control path for comparing direct Realtime with the Voice Live enhancement layer |

The Azure deployment used for the bounded validation reported `gpt-realtime` version `2025-08-28`, not `gpt-realtime-2.1` (a model that [Learn lists for Voice Live](https://learn.microsoft.com/azure/ai-services/speech-service/voice-live#supported-models-and-regions), accessed 2026-12-09); the evidence records the Azure Resource Manager metadata source with resource identifiers removed. User-visible input captions use `gpt-4o-transcribe`; model audio understanding and user-caption generation are separate protocol surfaces.

### Technology stack and call paths

The application has one default voice path and two optional comparison/management paths. Voice Live and direct Realtime reuse the checked-in English runtime instructions and local tool schemas. Foundry Agent mode instead takes persona and tool definitions from the caller-provided cloud Agent, while reusing the local dispatcher, confirmation boundary, audio/events, and Windows execution layer.

| Technology | Real role in this repository | Call boundary | Source evidence |
|---|---|---|---|
| Azure Voice Live API (`azure-ai-voicelive==1.3.0`) | Default and fully validated speech-to-speech path: `gpt-realtime`, Azure neural voice, `gpt-4o-transcribe`, multilingual Semantic VAD, noise suppression, server-reference echo cancellation, streaming audio, and function calling | Windows app ↔ Voice Live WebSocket | [src/backends/voicelive.py](src/backends/voicelive.py), [live evidence](evidence/live-validation.json) |
| Azure OpenAI GPT Realtime (`openai[realtime]==3.0.0`) | Optional direct Realtime control path for comparing the base `/openai/v1/realtime` protocol with Voice Live enhancements | Windows app ↔ Azure OpenAI Realtime | [src/backends/realtime.py](src/backends/realtime.py) |
| Microsoft Foundry Agent through Voice Live | Optional path where the cloud Agent definition owns persona and tool schemas; the client cannot inject runtime instructions or tools, but local Windows code still receives and executes declared device calls | Voice Live ↔ caller-provided Foundry Agent; Entra authentication only; not covered by the committed default-path live evidence | [src/backends/voicelive_agent.py](src/backends/voicelive_agent.py) |
| WebIQ Web Search | Live web and image search for general queries, shopping lookup, wallpaper discovery, and the explicit fallback after RSS source failures | Local tool ↔ WebIQ service | [src/tools/websearch.py](src/tools/websearch.py), [src/tools/vision.py](src/tools/vision.py), [src/tools/wallpaper.py](src/tools/wallpaper.py), [src/tools/news.py](src/tools/news.py) |
| Microsoft Graph API + MSAL | Default real email-delivery path using delegated `Mail.Send`, a recipient allowlist, and a locally protected token cache | Local tool ↔ `POST /v1.0/me/sendMail` | [src/graph_mail.py](src/graph_mail.py), [src/tools/mailer.py](src/tools/mailer.py) |
| Azure OpenAI chat and image APIs | Optional camera-frame analysis and news briefing through Chat Completions; optional wallpaper generation through an explicitly configured image deployment | Local tool ↔ caller-configured Azure OpenAI deployment | [src/aoai.py](src/aoai.py), [src/tools/vision.py](src/tools/vision.py), [src/tools/briefing.py](src/tools/briefing.py), [src/tools/wallpaper.py](src/tools/wallpaper.py) |
| Public data providers | Open-Meteo weather; RSS news feeds with WebIQ fallback; Yahoo Finance quotes with Tencent Stock Quote fallback | Local tool ↔ named public provider | [src/tools/weather.py](src/tools/weather.py), [src/tools/news.py](src/tools/news.py), [src/tools/stocks.py](src/tools/stocks.py) |
| Windows AIPC runtime | Tkinter UI, PyAudio PCM16 capture/playback, OpenCV camera capture, pycaw/Core Audio, WMI/CIM brightness, PowrProf power controls, trusted Win32 processes, and local files | Local process and Windows APIs; no cloud proxy for device actions | [app.py](app.py), [src/audio.py](src/audio.py), [src/camera.py](src/camera.py), [src/tools/desktop.py](src/tools/desktop.py), [src/tools/power.py](src/tools/power.py) |

The default validated path is **Voice Live**, not direct Realtime and not the Foundry Agent mode. Web search is implemented with **WebIQ**, not Bing. Microsoft Graph is the default mail transport; SMTP remains an explicitly selected compatibility path.

### Architecture

![Voice Live API for AIPC architecture](images/voice-live-aipc-architecture.svg)

*Solid blue is the default validated Voice Live path. Dashed purple paths are optional direct Realtime and Foundry Agent modes. Green paths are real local tool calls to Windows APIs or named external services.*

Runtime flow:

1. [src/audio.py](src/audio.py) captures PCM16 microphone audio and plays streamed response audio.
2. [src/backends/voicelive.py](src/backends/voicelive.py) opens the default Voice Live WebSocket and configures `gpt-realtime`, `gpt-4o-transcribe`, multilingual Semantic VAD, deep noise suppression, and server-reference echo cancellation. [src/backends/realtime.py](src/backends/realtime.py) and [src/backends/voicelive_agent.py](src/backends/voicelive_agent.py) are optional alternatives selected in the UI.
3. [src/agent_core.py](src/agent_core.py) correlates function calls and passes them to the shared dispatcher without exposing full arguments or results in UI events or logs.
4. [src/confirmation.py](src/confirmation.py) blocks protected actions until a later explicit user turn confirms the same argument digest with a valid one-time token.
5. [src/tools](src/tools) performs local Windows actions or calls the explicitly named external provider, then returns structured results to the voice backend.
6. The UI receives actual session/tool events through [src/events.py](src/events.py); it does not animate a fabricated execution trace.

### Executable assets

| Path | Contract |
|---|---|
| [app.py](app.py) | Tkinter application entrypoint, mode selection, voice state, camera preview, and tool cards |
| [src/backends/voicelive.py](src/backends/voicelive.py) | Primary Voice Live WebSocket path |
| [src/backends/realtime.py](src/backends/realtime.py) | Direct Azure OpenAI Realtime comparison path |
| [src/agent_core.py](src/agent_core.py) | Shared prompt and function-call orchestration |
| [src/confirmation.py](src/confirmation.py) | Later-turn, exact-argument authorization for high-impact actions |
| [src/tools](src/tools) | 25 definitions; 24 enabled by default; image generation requires an explicitly configured deployment |
| [scripts/preflight.py](scripts/preflight.py) | Offline session serialization or real backend acceptance probe |
| [scripts/smoke_tools.py](scripts/smoke_tools.py) | Live external-provider smoke tests; some cases change the desktop |
| [scripts/graph_login.py](scripts/graph_login.py) | One-time Microsoft Graph delegated login for mail delivery |
| [VoiceLiveAgent-dir.spec](VoiceLiveAgent-dir.spec) | PyInstaller onedir build used for the Windows executable |
| [scenario-manifest.json](scenario-manifest.json) | Dynamic-runtime versus test-fixture classification |
| [evidence/live-validation.json](evidence/live-validation.json) | Sanitized bounded live-run evidence |
| [scripts/pre_delivery_check.py](scripts/pre_delivery_check.py) | Fail-closed public, authenticity, evidence, README, and source gates |

### Local tool surface

The default public configuration registers 24 tools. A 25th tool, `generate_wallpaper_image`, registers only when `AZURE_OPENAI_IMAGE_DEPLOYMENT` is configured.

| Domain | Default tools |
|---|---|
| Voice and desktop | `get_system_volume`, `set_system_volume`, `set_system_mute`, `open_windows_app` |
| Display and power | `get_screen_brightness`, `set_screen_brightness`, `get_power_mode`, `set_power_mode`, `get_power_timeouts`, `set_power_timeout`, `set_system_timezone` |
| Camera and vision | `open_camera`, `close_camera`, `identify_object_with_camera`, `search_where_to_buy` |
| Live information | `get_current_time`, `get_weather`, `get_stock_quote`, `get_news_headlines`, `web_search` |
| Content and delivery | `create_news_briefing`, `send_email`, `search_wallpaper_image`, `set_desktop_wallpaper` |

Notable refusal paths:

- Ambiguous or unintelligible speech must not trigger a tool.
- Camera content is unavailable until the vision tool captures a frame.
- Shopping search requires an explicit buying/price question.
- Mail rejects an empty allowlist, unknown recipients, header newlines, oversized content, and any missing/replayed/expired/changed confirmation.
- Camera open/capture, timezone, power, wallpaper, image generation, and mail cannot execute in the request turn; they require a separate explicit confirmation.
- Wallpaper changes reject paths outside the configured wallpaper directory.
- Wallpaper downloads resolve each HTTPS hop once, reject any non-global DNS answer, connect TLS to that exact validated IP while verifying the original hostname, and reject nonstandard-port, oversized, or invalid-image responses.
- Windows applications and PowerShell resolve from trusted `%SystemRoot%` locations rather than caller-controlled `PATH` entries.

## Steps

Follow these steps on Windows to verify the offline gates first and then run the live Voice Live agent against your own Microsoft Foundry resource.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | Windows PC | Get the code, install `.venv`, and run offline gates (`sideEffects: []`) | `git clone`, `pip install -r requirements-dev.txt`, `python scripts\pre_delivery_check.py` | not recorded |
| 2 | Windows PC | Copy `.env.example` to `.env` and fill your Foundry endpoint and auth | `Copy-Item .env.example .env`, optional `az login` | not recorded |
| 3 | Windows PC | Run live Voice Live WebSocket preflight (no microphone) and optional smoke checks | `.\.venv\Scripts\python.exe -m scripts.preflight --mode voicelive` | not recorded |
| 4 | Windows PC | Start the Tkinter desktop voice agent (microphone and local-device access) | `.\run.cmd` | not recorded |
| 5 | Windows PC | Optional: authorize delegated Microsoft Graph `Mail.Send` | `.\.venv\Scripts\python.exe -m scripts.graph_login` | not recorded |
| 6 | Windows PC | Optional: build the PyInstaller onedir executable and run `--self-check` | `.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean VoiceLiveAgent-dir.spec` | not recorded |
| 7 | Windows PC | Optional: run the full CI gate sequence locally | `python scripts\pre_delivery_check.py`, `pip check`, `pip-audit` | not recorded |

### Prerequisites

- **OS and audio hardware:** Windows 10/11 on x64 or ARM64, with a microphone and speaker (headphones recommended).
- **Python:** Python 3.11, 3.12, or 3.13 (tested with `3.11.9` in live validation and `3.11`/`3.12`/`3.13` in CI).
- **Azure resource:** a [Microsoft Foundry resource](https://learn.microsoft.com/azure/ai-services/multi-service-resource) in a [Voice Live supported region](https://learn.microsoft.com/azure/ai-services/speech-service/regions?tabs=voice-live#regions).
- **Entra roles (for keyless auth):** `Cognitive Services User` and `Foundry User` on the Foundry resource.
- **Tools:** Git, and the Azure CLI for keyless authentication; the repository records neither version. The Python packages are pinned in `requirements.txt`, among them `azure-ai-voicelive[aiohttp]==1.3.0`, `openai[realtime]==3.0.0` and `msal==1.37.0`; the offline tests and the package build also install `requirements-dev.txt`, among them `pytest==9.0.3`, `pip-audit==2.9.0` and `pyinstaller==6.22.0`.
- **Optional accounts and keys:** an Azure OpenAI chat deployment for camera analysis and news briefings, a `WEBIQ_API_KEY` for web, shopping and wallpaper search, and a Microsoft Entra public-client app with delegated `Mail.Send` for Graph mail (step 5).
- **Cost:** the application runs on your own Windows PC, so no Azure VM is billed; the repository records no Voice Live or Azure OpenAI usage and no price ([Time and cost](#time-and-cost)).

### 1. Get the code, install dependencies, and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
Set-Location .\david-share
git sparse-checkout set Agents/Voice-Live-API-AIPC
Set-Location .\Agents\Voice-Live-API-AIPC
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m scripts.preflight --mode voicelive --dry-run
.\.venv\Scripts\python.exe scripts\pre_delivery_check.py
```

The offline gates need no Azure credentials, microphone, or desktop mutations and end with:

```text
[PASS] voicelive 会话配置可序列化，已声明 24 个工具
dry-run 通过
PRE_DELIVERY_CHECK=PASS
```

**Done-When:** `.venv\Scripts\python.exe` imports `azure.ai.voicelive`, `.env` remains untracked, dry-run reports 24 tools, and `scripts/pre_delivery_check.py` exits `0` with all 63 pytest checks passing.

### 2. Configure Voice Live

Edit `.env` (ignored by Git) and set your own resource values:

```ini
AZURE_VOICELIVE_ENDPOINT=https://<your-resource>.services.ai.azure.com/
AZURE_VOICELIVE_MODEL=gpt-realtime
AZURE_VOICELIVE_VOICE=zh-CN-XiaoxiaoMultilingualNeural
AZURE_VOICELIVE_API_KEY=<your-api-key>
```

API key authentication is the shortest local-demo path. For keyless authentication, leave `AZURE_VOICELIVE_API_KEY` empty, set a project-specific `AZURE_CONFIG_DIR`, sign in with Azure CLI, and select the intended subscription:

```powershell
$env:AZURE_CONFIG_DIR = "$HOME\.azure-voice-live-aipc"
az login
az account set --subscription <your-subscription-id>
az account show --query "{name:name,id:id,tenantId:tenantId}" -o table
```

**Done-When:** the selected identity has `Cognitive Services User` and `Foundry User` on the same resource named by `AZURE_VOICELIVE_ENDPOINT`.

### 3. Run real backend acceptance

```powershell
.\.venv\Scripts\python.exe -m scripts.preflight --mode voicelive
```

This opens a real Voice Live WebSocket and waits for `session.updated`; it does not start microphone capture. To test the six external information/search providers separately, run `.\.venv\Scripts\python.exe -m scripts.smoke_tools`.

**Done-When:** the service accepts the model, voice, transcription, VAD, and all 24 default tools (`session.updated`).

### 4. Start the application

```powershell
.\run.cmd
```

Select **Start conversation**. Use headphones for the most predictable demo path.

For an English recording, begin with: **“Please speak English for this demo and keep using English until I explicitly request another language.”** The selection remains active across later turns, even if a turn quotes or practices another language. To switch back, explicitly say: **“Please switch to Chinese.”**

**Done-When:** the UI reports that the microphone is open, the agent follows the explicitly selected language across later turns, and a harmless tool such as time or weather completes in the tool panel.

### 5. Optional integrations

#### Microsoft Graph mail

The default mail transport is Microsoft Graph and sends real mail. Full setup instructions are in [docs/GRAPH-MAIL-SETUP.md](docs/GRAPH-MAIL-SETUP.md). Create a Microsoft Entra public-client application, enable public-client flows, grant delegated `Mail.Send`, and configure:

```ini
MAIL_TRANSPORT=graph
GRAPH_CLIENT_ID=<your-public-client-application-id>
GRAPH_AUTHORITY=https://login.microsoftonline.com/<your-tenant-id>
MAIL_DEFAULT_RECIPIENT=user@example.com
MAIL_ALLOWED_RECIPIENTS=user@example.com
```

For personal Microsoft accounts, `GRAPH_AUTHORITY=https://login.microsoftonline.com/consumers` is supported. Perform the one-time delegated login:

```powershell
.\.venv\Scripts\python.exe -m scripts.graph_login
```

The MSAL cache is stored locally as `.msal_token_cache.json` and is ignored by Git. Before every read, Windows DACLs must be non-inherited and grant Full Control only to the current SID and `SYSTEM`; insecure legacy/fallback caches are rejected. Updates are written to a temporary file, flushed, secured, and atomically installed. Access tokens expire and are refreshed silently while the delegated refresh grant remains valid. Revoked consent, account security changes, long inactivity, or cache deletion require login again.

#### Search, vision, images, and briefings

- `WEBIQ_API_KEY` enables general web search, shopping lookup, and wallpaper-image search.
- `AZURE_OPENAI_ENDPOINT` plus `AZURE_OPENAI_CHAT_DEPLOYMENT` enable camera-frame analysis and news briefing generation.
- `AZURE_OPENAI_IMAGE_DEPLOYMENT` enables the optional 25th tool for image generation.
- `MAIL_TRANSPORT=smtp` enables the explicit SMTP path for providers that still allow authenticated SMTP.

Every unavailable optional dependency fails explicitly. It never turns into demo data.

### 6. Build the Windows onedir package and run CI gates

Build the Windows onedir executable:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean VoiceLiveAgent-dir.spec
```

Run `dist\VoiceLiveAgent\VoiceLiveAgent.exe` with the entire `VoiceLiveAgent` directory intact. Place the local `.env` next to the EXE. Do not publish an executable containing credentials.

**Done-When:** `dist\VoiceLiveAgent\VoiceLiveAgent.exe --self-check` exits `0` and writes `SELF_CHECK=PASS` to `dist\VoiceLiveAgent\self_check.txt`.

Deterministic CI is Windows-only because the runtime imports Windows audio and device APIs (see [docs/TESTING.md](docs/TESTING.md)):

```powershell
.\.venv\Scripts\python.exe scripts\audit_public_content.py
.\.venv\Scripts\python.exe scripts\demo_code_validator.py
.\.venv\Scripts\python.exe scripts\validate_evidence.py
.\.venv\Scripts\python.exe scripts\validate_readmes.py
.\.venv\Scripts\python.exe scripts\pre_delivery_check.py
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\pip-audit.exe --local --progress-spinner off --timeout 15
```

CI does not call Azure, open the microphone/camera, send mail, change wallpaper, or mutate power settings. Live validation remains an explicit operator action through `preflight`, `smoke_tools`, and the GUI.

### If a step stops

| You see | Do |
|---|---|
| `MissingConfig` (`缺少环境变量 <NAME>`) | Confirm `.env` is beside `app.py` or the packaged EXE and contains the named key |
| `[FAIL] 30 秒内未收到 session.updated` or Entra Voice Live authorization failure | Confirm isolated `AZURE_CONFIG_DIR` identity, selected subscription, `Cognitive Services User`, and `Foundry User` |
| `GraphAuthRequired` or Graph mail requests login | Rerun `.\.venv\Scripts\python.exe -m scripts.graph_login`; verify app registration, delegated `Mail.Send`, authority, and recipient allowlist |
| `Confirmation token is invalid or expired` or `Action arguments changed` | Protected actions expire after `120` seconds and bind to unchanged arguments; request the action again and confirm in a separate user turn |
| `未配置 MAIL_ALLOWED_RECIPIENTS` or recipient rejected | Add the target address to `MAIL_ALLOWED_RECIPIENTS` in `.env`; an empty allowlist denies all mail delivery |
| `非公网地址` or `重定向超过 5 次` during wallpaper download | Wallpaper downloads reject private/non-global IPs and more than `5` redirects; retry with another public image query |
| Camera is unavailable or black | Check Windows camera privacy, physical shutter, other camera apps, and RDP video-device redirection |
| Brightness tool fails | WMI brightness applies to compatible internal displays; external monitors commonly require DDC/CI |
| RSS or market provider fails | Read the explicit provider error; configured real-provider fallbacks may still be blocked or throttled |
| UI shows stale Windows power values | Close and reopen Windows Settings; the tool response includes values read back from PowrProf |

### Official sources, license, and security

- [Voice Live API Overview](https://learn.microsoft.com/azure/ai-services/speech-service/voice-live)
- [How to use the Voice Live API](https://learn.microsoft.com/azure/ai-services/speech-service/voice-live-how-to)
- [Voice Live supported regions](https://learn.microsoft.com/azure/ai-services/speech-service/regions?tabs=voice-live#regions)
- [Official Voice Live samples](https://github.com/microsoft-foundry/voicelive-samples)
- [Azure OpenAI Realtime audio](https://learn.microsoft.com/azure/ai-foundry/openai/how-to/realtime-audio)
- [Microsoft Graph `user: sendMail`](https://learn.microsoft.com/graph/api/user-sendmail)
- [Microsoft identity platform refresh tokens](https://learn.microsoft.com/entra/identity-platform/refresh-tokens)

Licensed under [MIT](LICENSE). See [SECURITY.md](SECURITY.md) before enabling camera, device-control, or mail features, [PUBLIC-MANIFEST.md](PUBLIC-MANIFEST.md) for public/excluded content boundaries, [CONTRIBUTING.md](CONTRIBUTING.md) before proposing changes, and [SUPPORT.md](SUPPORT.md) for issue reporting.
