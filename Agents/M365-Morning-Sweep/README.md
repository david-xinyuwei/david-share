# M365 Morning Sweep: Personal MSA and Enterprise Microsoft Graph Auth with an Azure OpenAI Live Dashboard Server

[![Graph API](https://img.shields.io/badge/Microsoft_Graph-Personal%20MSA%20%2B%20Enterprise%20%2B%20SP-0078D4)](#results)
[![Runtime](https://img.shields.io/badge/runtime-Python%203.10%2B%20%C2%B7%20Azure%20OpenAI-0078D4)](#steps)
[![Validated](https://img.shields.io/badge/validated-2026--06--01-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-24%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Teams or individual users who want Azure OpenAI to triage Microsoft 365 emails, calendar events, Teams chats, and contacts often hit a gap when Copilot for M365 is unavailable, a consumer Outlook.com account has no tenant admin, or an application needs a custom JSON schema and desktop dashboard. This folder records the Microsoft Graph authentication path and the public live dashboard server [`live_server.py`](live_server.py) for that pattern (companion collector scripts and the full frontend live in the private repository [david-xinyuwei/M365-Morning-Sweep](https://github.com/david-xinyuwei/M365-Morning-Sweep)). It answers 4 questions:

1. Can a personal Microsoft account (Outlook.com, Hotmail, or Live) sign in to Microsoft Graph without tenant admin consent, and which endpoints and channels work?
2. How does one server switch across Personal Microsoft account, Enterprise delegated, and App-only Service Principal modes without exposing secrets in the browser?
3. How does `live_server.py` serve the dashboard and avoid redundant Azure OpenAI calls without a web framework?
4. What structured briefing outputs, persona draft rewriting, email sending, and optional Azure data-layer capabilities does the server expose?

The answers are under [Results](#results). The full architecture diagram, dashboard feature breakdown, Entra ID setup, and configuration reference are in [`docs/EXPLANATION.md`](docs/EXPLANATION.md), and the offline test specification is in [`docs/TESTING.md`](docs/TESTING.md). The recording below walks through the full dashboard. To run the offline tests here or reproduce the live setup with the companion source repository, follow the [Steps](#steps).

https://github.com/user-attachments/assets/b1e512de-10fe-458b-863d-4edbbc043288

What the video shows: the author's screen recording of the dashboard (1 minute 21 seconds, no sound). It starts on a work account in a Microsoft Entra ID tenant, whose briefing includes Teams chats. The Connect M365 wizard then adds a personal Outlook.com account through the device-code page and the Microsoft sign-in, and marks the Microsoft Teams channel unavailable for that account. The Briefing, Insights and Drafts & History tabs and the Compact Launcher appear along the way. Gray blocks cover the account addresses, the browser address bar, the app name and sign-in location in the account-security items, and a desktop notification.

<img src="images/graph-auth-flow/01-device-code-enter-code.png" width="900" alt="Microsoft device-code login page at microsoft.com/link showing the Enter code prompt where the user enters the code printed by the CLI or Connect M365 wizard.">

What the figure shows: step 1 of the personal Microsoft account device-code flow at `microsoft.com/link`, where the user enters the code issued against the `consumers` authority without entering a tenant ID. It is the author's screenshot captured during the 2026-06-01 validation.

4 things to know before you start:

- **Validation date and unrecorded metadata.** Live Microsoft Graph validation, OpenID metadata checks, and M365 Personal/Family pricing were recorded on 2026-06-01; Azure region, OS version, Python patch version, and live step durations were not recorded, and Microsoft pricing or API behavior may have changed since 2026-06-01.
- **Public vs. private files.** This public folder holds [`live_server.py`](live_server.py), 5 redacted screenshots under [`images/graph-auth-flow/`](images/graph-auth-flow/), and 24 offline unit tests in [`tests/test_offline.py`](tests/test_offline.py). Companion modules (`morning_sweep.py`, `dashboard.html`, `data_layer.py`, `setup_infra.py`, `requirements.txt`, `.env.example`) are in the private repository [david-xinyuwei/M365-Morning-Sweep](https://github.com/david-xinyuwei/M365-Morning-Sweep) ([request access](https://github.com/david-xinyuwei/david-share/issues)); running `live_server.py` alone from this folder raises `ModuleNotFoundError`.
- **Positioning.** This project is a programmable Microsoft Graph API fallback and companion pattern, not a replacement for Microsoft 365 Copilot or WorkIQ.
- **Preview API and default credentials.** `live_server.py` defaults to Azure OpenAI API version `2025-04-01-preview` (preview as of 2026-06-01), deployment `gpt-4o`, and Basic Auth `admin` / `changeme`; change `DASHBOARD_PASSWORD` before exposing port 8088 beyond localhost.

## Results

4 results, in the order of the work:

1. [Personal Microsoft accounts complete Graph device-code auth without admin consent](#result-1-personal-microsoft-accounts-complete-graph-device-code-auth-without-admin-consent): validated on 2026-06-01 on a real Outlook.com account via `consumers` (shared consumer tenant `9188040d-6c67-4c5b-b112-36a304b66dad`), returning HTTP 200 on `/me`, 5 messages on `/me/messages`, and 0 current events on `/me/calendarView`, across 6 delegated scopes and 3 of 4 channels (Teams returns HTTP 403; device code expires in 15 minutes).
2. [One codebase switches across three auth profiles without browser secrets](#result-2-one-codebase-switches-across-three-auth-profiles-without-browser-secrets): `live_server.py` switches between 6 scopes (`personal`) and 7 scopes (`enterprise`, adding `Chat.Read`) across free Outlook.com, M365 Personal (99.99 USD/yr), and M365 Family (129.99 USD/yr) by authority URL alone, while `app-only` returns 5 server environment variables and 4 application permissions instead of taking secrets in the browser.
3. [live_server.py serves 13 REST endpoints with MD5-gated polling and Basic Auth](#result-3-live_serverpy-serves-13-rest-endpoints-with-md5-gated-polling-and-basic-auth): the 1,192-line standard-library server on port 8088 exposes 2 public endpoints (`/api/health`, `/api/schema`) and 11 Basic Auth endpoints, polls Graph every 15 seconds (168-hour default lookback, adjustable from 1 to 720 hours), enforces a 1,048,576-byte (1 MB) POST cap, and polls `/api/data` every 10 seconds (`10,000` ms) in its fallback HTML.
4. [Briefing schema, persona draft rewriting, Graph sendMail, and optional data layer](#result-4-briefing-schema-persona-draft-rewriting-graph-sendmail-and-optional-data-layer): `/api/schema` defines 7 core briefing groups, `POST /api/optimize-draft` rewrites drafts across 4 styles (`gpt-4o`, `max_completion_tokens=500`, API `2025-04-01-preview`), `POST /api/send-mail` posts via Graph `/me/sendMail` (HTTP 202, 30 s timeout, attachments up to 3 MB in the dashboard), and `/api/insights` reads the latest 20 Cosmos DB analyses alongside optional 3,072-dimension AI Search indexes.

Where they come from: result 1 and the consumer pricing facts come from the 2026-06-01 live validation on an Outlook.com account, Microsoft identity platform OpenID metadata, Microsoft Learn documentation, and the 5 redacted screenshots in [`images/graph-auth-flow/`](images/graph-auth-flow/), documented in full in [`docs/EXPLANATION.md`](docs/EXPLANATION.md). Results 2 to 4 come directly from [`live_server.py`](live_server.py) and are checked offline by the 24 unit tests in [`tests/test_offline.py`](tests/test_offline.py) (details in [`docs/TESTING.md`](docs/TESTING.md)).

### Result 1: Personal Microsoft accounts complete Graph device-code auth without admin consent

<img src="images/graph-auth-flow/05-personal-account-consent-real-redacted.png" width="420" alt="Redacted real Outlook.com Microsoft Graph consent screen listing delegated permissions for Mail.Read, Calendars.Read, Contacts.Read, People.Read, User.Read, and offline access, with Deny and Accept buttons.">

<img src="images/graph-auth-flow/06-personal-account-all-done-redacted.png" width="900" alt="Microsoft confirmation page after the personal Microsoft account device-code flow: heading All done!, then You're now signed in to the sample Graph API app.">

Both screenshots are redacted captures from the 2026-06-01 Outlook.com validation (all 5 steps are in [`images/graph-auth-flow/`](images/graph-auth-flow/)). Every personal Microsoft account is backed by Microsoft's shared consumer tenant `9188040d-6c67-4c5b-b112-36a304b66dad`; MSAL expands `consumers` to `https://login.microsoftonline.com/consumers`, so users accept permissions directly with no tenant admin approval.

| Check (2026-06-01) | Observed result | Source |
|---|---|---|
| OpenID metadata (`consumers`) | Issuer returned `https://login.microsoftonline.com/9188040d-6c67-4c5b-b112-36a304b66dad/v2.0` | Microsoft identity platform OpenID metadata, [`docs/EXPLANATION.md`](docs/EXPLANATION.md) |
| Device-code lifetime and tenant modes | Supports `/common`, `/consumers`, `/organizations`, or tenant GUID; user code expires in 15 minutes | [Microsoft Learn — device code flow](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-device-code) |
| Outlook.com live Graph read | `/me` returned HTTP 200, `/me/messages` returned 5 messages, `/me/calendarView` returned 0 current events | 2026-06-01 validation, [`docs/EXPLANATION.md`](docs/EXPLANATION.md) |
| Personal delegated scopes and channels | 6 scopes (`User.Read`, `Mail.Read`, `Mail.Send`, `Calendars.Read`, `Contacts.Read`, `People.Read`); 3 of 4 channels active (`Mail`, `Calendar`, `People`); `Teams` disabled because `/me/chats` returns HTTP 403 on consumer accounts | [`live_server.py`](live_server.py), [`docs/EXPLANATION.md`](docs/EXPLANATION.md) |
| ROPC (username/password) on personal MSA | Failed in MSAL Python with `Unable to find wstrust endpoint from MEX`; use device code, auth code, or interactive flows | 2026-06-01 validation, [`docs/EXPLANATION.md`](docs/EXPLANATION.md) |
| Gmail address used as MSA login alias | `/me` returns HTTP 200, but `emails_count=0` because Graph reads only the Microsoft consumer mailbox, not Gmail | [`docs/EXPLANATION.md`](docs/EXPLANATION.md) |

Documented `--smoke-test` output shape for a personal Microsoft account (prints counts only, never email subjects or bodies):

```json
{
    "auth_profile": "personal",
    "authority_tenant": "consumers",
    "teams_enabled": false,
    "scopes": ["User.Read", "Mail.Read", "Mail.Send", "Calendars.Read", "Contacts.Read", "People.Read"],
    "profile_ok": true,
    "emails_count": 5,
    "calendar_count": 3,
    "chats_count": 0,
    "people_count": 5,
    "result": "PASS"
}
```

### Result 2: One codebase switches across three auth profiles without browser secrets

In [`live_server.py`](live_server.py), switching between Personal and Enterprise delegated authentication changes only the authority URL (`consumers` vs. `organizations` or `<tenant_id>`) and whether `Chat.Read` is requested; downstream Graph endpoints (`/me/messages`, `/me/calendarView`, `/me/people`) stay identical. Free and paid personal accounts share the `consumers` authority with zero code changes (pricing retrieved 2026-06-01 from [Microsoft 365 Personal pricing](https://www.microsoft.com/en-us/microsoft-365/buy/microsoft-365) and [Graph auth tenant parameter](https://learn.microsoft.com/en-us/graph/auth-v2-user)).

| Profile or account type | Authority | Permissions | Active channels | Browser secrets and notes |
|---|---|---|---|---|
| `personal` — Free Outlook.com / Hotmail / Live (free, 5 GB OneDrive) | `consumers` | 6 delegated scopes (no `Chat.Read`) | 3 of 4 (`Mail`, `Calendar`, `People`; `Teams` off) | User-only consent; no tenant ID field; app needs `signInAudience` supporting personal accounts ([supported accounts](https://learn.microsoft.com/en-us/entra/identity-platform/supported-accounts-validation)) |
| `personal` — M365 Personal (99.99 USD/yr, 1 TB) / M365 Family (129.99 USD/yr, 1 TB/person) | `consumers` | Same MSA identity path; zero code change | Mail, Calendar, Contacts; personal Teams available to subscribers | Pricing as of 2026-06-01; `live_server.py` disables `Chat.Read` under `profile="personal"` |
| `enterprise` — Work or school M365 | `organizations` or `<tenant_id>` | 7 delegated scopes (adds `Chat.Read`; 6 if `enable_teams=false`) | 4 of 4 (`Mail`, `Calendar`, `Teams`, `People`) | End-user or tenant admin consent; `Chat.Read` often triggers admin review |
| `app-only` — Service Principal | `<SP_TENANT>` | 4 application permissions (`Mail.Read`, `Calendars.Read`, `User.Read.All`, `Chat.Read.All`) | Target user mailbox, calendar, chats per app permissions | Returns `admin_configuration_required` + 5 env vars (`USE_SP_AUTH=true`, `SP_TENANT`, `SP_CLIENT_ID`, `SP_CLIENT_SECRET`, `SP_TARGET_USER`); secrets are never entered in the browser |

Cached delegated accounts are enumerated across up to 4 authorities (`consumers`, `organizations`, `AUTHORITY_TENANT`, `TENANT_ID`), classified as `personal` when `realm` equals `consumers` or `9188040d-6c67-4c5b-b112-36a304b66dad`, persisted to `.m365_connection.json`, and managed per account via `POST /api/m365/select` and `POST /api/m365/disconnect` without signing the user out of Microsoft in the browser.

### Result 3: live_server.py serves 13 REST endpoints with MD5-gated polling and Basic Auth

[`live_server.py`](live_server.py) (1,192 lines) runs on Python's standard-library `http.server.ThreadingHTTPServer` (default port `8088`, Basic Auth `admin` / `changeme`, realm `Morning Sweep`). Its background loop polls Graph every `15` seconds (`EMAIL_HOURS=168`, i.e., 7 days; `/api/refresh` accepts `1` to `720` hours) and computes an MD5 digest (`get_data_hash`) over sorted email subjects plus each chat's `lastMessagePreview` timestamp and first `50` characters (falling back to chat `id`). Azure OpenAI runs in a background thread only when that digest changes. POST handlers enforce `0 < Content-Length <= 1,048,576` bytes (`1` MB). When `dashboard.html` is absent, `GET /` serves the embedded `DASHBOARD_HTML`, which refreshes `/api/data` every `10` seconds (`10,000` ms via `setInterval` — note that the file header mentions SSE, while the embedded fallback polls `/api/data`).

| Endpoint | Method | Auth | Behavior in `live_server.py` |
|---|---|---|---|
| `/` (also `/dashboard.html`, `/morning_sweep_dashboard.html`) | GET | Basic Auth | Serves `dashboard.html` with injected `window.__M365_DEFAULTS__`, or falls back to embedded `DASHBOARD_HTML` |
| `/api/data` | GET | Basic Auth | Returns `current_data` JSON under a thread lock |
| `/api/health` | GET | Public | Returns `status` (`warming_up` or `ok`), `email_hours`, `poll_interval`, `emails_count`, `contacts_count`, `uptime_check` |
| `/api/schema` | GET | Public | Returns API endpoint list (all 13 routes) and JSON data schema |
| `/api/insights` | GET | Basic Auth | Queries Cosmos DB `analyses` (latest 20) and `profiles` containers |
| `/api/m365/status` | GET | Basic Auth | Returns active profile, authority, cached accounts, `connection_state`, and 4-channel status |
| `/api/m365/connect/start` | POST | Basic Auth | Starts device-code flow for `personal` / `enterprise`, or returns admin config guidance for `app-only` |
| `/api/m365/connect/status` | GET | Basic Auth | Polls a pending device-code flow (`pending`, `connected`, `expired`, `failed`, or HTTP 404 `not_found`) |
| `/api/m365/select` | POST | Basic Auth | Switches active cached account, persists `.m365_connection.json`, resets hash, and triggers refresh (omitted from the earlier 12-row table in [`docs/EXPLANATION.md`](docs/EXPLANATION.md)) |
| `/api/m365/disconnect` | POST | Basic Auth | Removes one cached account (or all if `username` omitted) from the MSAL cache |
| `/api/send-mail` | POST | Basic Auth | Validates `to`, `subject`, `body`, acquires non-interactive Graph token, posts to `/me/sendMail` or `/users/{SP_TARGET_USER}/sendMail` |
| `/api/optimize-draft` | POST | Basic Auth | Rewrites a draft for a recipient persona via Azure OpenAI (`gpt-4o`) |
| `/api/refresh` | POST | Basic Auth | Optionally updates `EMAIL_HOURS` (`1` to `720`), resets `last_hash`, and starts an async Graph + LLM refresh |

### Result 4: Briefing schema, persona draft rewriting, Graph sendMail, and optional data layer

| Capability | Endpoint or module | Parameters and limits | Source |
|---|---|---|---|
| Structured briefing JSON | `GET /api/schema`, `run_analysis` | 7 core schema groups (`priority_emails`, `action_items` with `P0`/`P1`/`P2`, `cross_check_insights`, `contact_profiles`, `relationship_network`, `draft_replies`, plus `greeting` and `_meta` token counts; full agent adds `today_schedule`); `recent_chats` keeps up to 10 messages per chat, HTML-stripped and truncated to 200 characters | [`live_server.py`](live_server.py), [`docs/EXPLANATION.md`](docs/EXPLANATION.md) |
| Persona draft rewriting | `POST /api/optimize-draft` | 4 communication styles (`direct`, `formal`, `detail-oriented`, `casual`), default `gpt-4o`, API version `2025-04-01-preview`, `temperature=0.5`, `max_completion_tokens=500` | [`live_server.py`](live_server.py) |
| Email delivery with attachments | `POST /api/send-mail` | Silent cached delegated token or SP client credentials (never starts interactive login); Graph `/me/sendMail` or `/users/{SP_TARGET_USER}/sendMail`, HTTP `202` success, `30` s timeout; base64 `fileAttachment` items (dashboard documents up to `3` MB per file; server POST body capped at `1` MB) | [`live_server.py`](live_server.py), [`docs/EXPLANATION.md`](docs/EXPLANATION.md) |
| Optional Azure data layer | `GET /api/insights`, `setup_infra.py` (`USE_DATA_LAYER=true`) | Cosmos DB database `morning_sweep` (`analyses` returns latest 20 entries, `profiles` tracks contacts); Azure AI Search `emails` and `chats` indexes (`text-embedding-3-large`, HNSW `3,072` dimensions); Foundry IQ Knowledge Base `morning-sweep-kb` | [`live_server.py`](live_server.py), [`docs/EXPLANATION.md`](docs/EXPLANATION.md) |

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Live Microsoft Graph sign-in and reads on a real Outlook.com account, 2026-06-01 (`consumers` device code, `/me`, `/me/messages`, `/me/calendarView`; result 1; step 2 runs this check with `--smoke-test`) | not recorded (no machine, OS version or Python patch version) | not recorded | no Azure charge: Microsoft Graph and Microsoft sign-in calls only |
| CLI briefing with Azure OpenAI (step 3) | your machine with the companion repository; Azure OpenAI deployment `gpt-4o` by default, region not recorded | not recorded | not computed: the Azure OpenAI calls are billed, and this folder records no token count, deployment type or price |
| Live dashboard server (step 4) | your machine with the companion repository, `http://localhost:8088` | not recorded | not computed: Azure OpenAI is called only when the polled Graph data changes (result 3); no token count or price recorded |
| Optional Azure data layer: AI Search indexes, Cosmos DB containers and the Foundry IQ knowledge base (step 5) | your machine with the companion repository, against Azure AI Search, Azure Cosmos DB and Foundry IQ; SKU and region not recorded | not recorded | not computed: no VM; AI Search, Cosmos DB and the `text-embedding-3-large` calls are billed by their own meters, and this folder records no price |
| The 24 offline tests of step 1, without the clone | your machine, Python standard library only; measured on Windows 11 with Python 3.13.17 | under 2 seconds: 0.89 to 1.16 s per run in 3 runs on 2026-12-08, Python start-up included; unittest reported 0.56 to 0.71 s | no Azure charge |

Where these come from: [`docs/EXPLANATION.md`](docs/EXPLANATION.md) records the results and the date of the 2026-06-01 validation but not how long it took, and the notes under [Purpose](#purpose) state that the live step durations were not recorded; no file in this folder records a time for steps 2 to 5. The offline-test times come from 3 runs of `python -m unittest discover -s tests` on 2026-12-08, timed with PowerShell `Measure-Command`. No stage uses an Azure VM, so no list price from the Azure Retail Prices API (Linux pay-as-you-go, read on 2026-12-08) applies. The Azure OpenAI calls of steps 3 to 5 and the Azure AI Search, Azure Cosmos DB and Foundry IQ resources of step 5 are billed, and this folder records none of their prices or usage. The figures leave out storage, network and idle time.

## Steps

Step 1 runs offline directly from this public folder with Python's standard library. Steps 2 to 5 require the companion files from the private repository [david-xinyuwei/M365-Morning-Sweep](https://github.com/david-xinyuwei/M365-Morning-Sweep) and your own Entra ID and Azure OpenAI resources.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | sparse-checkout this folder and run the 24 offline unit tests | `git sparse-checkout set Agents/M365-Morning-Sweep`, `python -m unittest discover -s tests -v` | under 1 minute |
| 2 | your machine (with companion repo) | install dependencies, configure `.env`, and run Graph `--smoke-test` | `pip install -r requirements.txt`, `python morning_sweep.py --login --smoke-test --hours 24` | not recorded |
| 3 | your machine (with companion repo) | generate a CLI briefing and cache the MSAL token | `python morning_sweep.py --login --hours 24` | not recorded |
| 4 | your machine (with companion repo) | start the live dashboard server on port 8088 | `python live_server.py` | not recorded |
| 5 (Optional) | your machine (with companion repo) | create AI Search indexes, Cosmos DB containers, and Foundry IQ KB | `python setup_infra.py --all` | not recorded |

Prerequisites:

- **Tools.** Python 3.10+ (step 1 needs the standard library only; exact Python patch version and OS of the 2026-06-01 validation were not recorded).
- **Companion source repository (steps 2 to 5 only).** [`live_server.py`](live_server.py) imports `msal` and `morning_sweep`. Request access to [david-xinyuwei/M365-Morning-Sweep](https://github.com/david-xinyuwei/M365-Morning-Sweep) via [david-share issues](https://github.com/david-xinyuwei/david-share/issues) to obtain `morning_sweep.py`, `dashboard.html`, `data_layer.py`, `setup_infra.py`, `requirements.txt`, and `.env.example`.
- **Microsoft Entra ID app registration (steps 2 to 4).** Set `signInAudience` to `PersonalMicrosoftAccount` or `AzureADandPersonalMicrosoftAccount` for personal accounts, with delegated permissions `User.Read`, `Mail.Read`, `Mail.Send`, `Calendars.Read`, `Contacts.Read`, `People.Read` (add `Chat.Read` for enterprise). For Service Principal mode, grant application permissions `Mail.Read`, `Calendars.Read`, `Chat.Read.All`, and `User.Read.All` with tenant admin consent.
- **Azure OpenAI and optional data layer (steps 3 to 5).** An Azure OpenAI resource with a chat completion deployment (default `gpt-4o`, API version `2025-04-01-preview`). Step 5 additionally requires Azure AI Search (`text-embedding-3-large`, 3,072 dimensions), Azure Cosmos DB, and Foundry IQ credentials.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/M365-Morning-Sweep
cd Agents/M365-Morning-Sweep

python -m unittest discover -s tests -v
```

The test command calls no M365 or Azure endpoint and ends with:

```text
Ran 24 tests in <n>s

OK
```

### 2. Configure environment and validate Graph auth

From the full companion repository directory, install dependencies, configure `.env`, and run `--smoke-test` for the target auth profile (prints counts only, never email contents):

```bash
pip install -r requirements.txt
cp .env.example .env

# Personal Microsoft account (Outlook.com / Hotmail / Live)
export GRAPH_AUTH_PROFILE=personal
export AUTHORITY_TENANT=consumers
export TENANT_ID=
export ENABLE_TEAMS=false
python morning_sweep.py --login --smoke-test --hours 24

# Enterprise delegated (work/school M365)
export GRAPH_AUTH_PROFILE=enterprise
export AUTHORITY_TENANT=organizations
export TENANT_ID=your-tenant-id
export ENABLE_TEAMS=true
python morning_sweep.py --login --smoke-test --hours 24

# App-only / Service Principal
export USE_SP_AUTH=true
export SP_TENANT=your-tenant-id
export SP_CLIENT_ID=your-sp-client-id
export SP_CLIENT_SECRET=your-sp-client-secret
export SP_TARGET_USER=user@yourtenant.com
python morning_sweep.py --smoke-test --hours 24
```

Expected output matches the JSON shape shown under [Result 1](#result-1-personal-microsoft-accounts-complete-graph-device-code-auth-without-admin-consent) with `"profile_ok": true` and `"result": "PASS"`.

### 3. Run the CLI briefing

```bash
export $(grep -v '^#' .env | xargs)

# First run: interactive device-code login, caches token at ~/.morning_sweep_token_cache.json
python morning_sweep.py --login --hours 24

# Subsequent runs: cached token, 48-hour lookback, save JSON output
python morning_sweep.py --hours 48 -o briefing.json

# Fetch Graph data only without calling Azure OpenAI
python morning_sweep.py --no-ai

# Enable AI Search + Cosmos DB + Foundry IQ enrichment (168-hour lookback)
python morning_sweep.py --data-layer --hours 168
```

### 4. Start the live dashboard server

```bash
export $(grep -v '^#' .env | xargs)
python live_server.py
```

When companion modules are present, `live_server.py` starts on `http://localhost:8088` and prints the following. The WARNING line appears while `DASHBOARD_PASSWORD` is still the default `changeme` (user `admin`); on later starts, once `morning_sweep_output.json` exists, a `Loaded existing data` line comes first:

```text
⚠️  WARNING: DASHBOARD_PASSWORD is set to default. Change it in .env before production use!

============================================================
🌅 Morning Sweep — LIVE Dashboard
   👉 http://localhost:8088
   Poll: every 15s | Azure OpenAI: only on data change
============================================================

🌐 Server running → open http://localhost:8088
   Press Ctrl+C to stop
```

Check `GET http://localhost:8088/api/health` (no auth required) for `status` (`warming_up` until the first poll finishes, then `ok`) and `GET http://localhost:8088/api/schema` for the 13 routes.

### 5. Optional: provision the Azure data layer

```bash
# Requires SEARCH_ENDPOINT, SEARCH_KEY, COSMOS_ENDPOINT, COSMOS_KEY
python setup_infra.py --setup
python setup_infra.py --ingest
python setup_infra.py --all
```

### If a step stops

| You see | Do |
|---|---|
| `ModuleNotFoundError: No module named 'morning_sweep'` or `'msal'` | Run step 1 only for offline checks in this public folder; obtain the companion files from [david-xinyuwei/M365-Morning-Sweep](https://github.com/david-xinyuwei/M365-Morning-Sweep) and run `pip install -r requirements.txt` for steps 2 to 5 |
| `401 Unauthorized` on `/` or `/api/*` | Send HTTP Basic Auth matching `DASHBOARD_USER` / `DASHBOARD_PASSWORD` (defaults `admin` / `changeme`); only `/api/health` and `/api/schema` are public |
| `Invalid Content-Length (max 1048576)` or `Invalid request body` | Keep POST JSON payloads non-empty and at or below `1,048,576` bytes (`1` MB) |
| `Missing required field: <to\|subject\|body>` on `/api/send-mail` | Include non-empty `to`, `subject`, and `body` fields in the JSON payload |
| `No cached M365 login found` or `Cached M365 token is expired or missing Mail.Send` | Complete sign-in via the Connect M365 wizard or `python morning_sweep.py --login` (web actions never launch interactive device-code prompts), and confirm `Mail.Send` is granted |
| `CLIENT_ID is not configured`, `Enter the email address you want to connect.`, or `Unsupported M365 connection profile` | Pass a valid profile (`personal`, `enterprise`, `app-only`), configure `CLIENT_ID`, and provide an email address with `@` for delegated profiles |
| `Connection flow not found or expired` or `Device code expired. Start a new connection.` | Start a new `/api/m365/connect/start` flow; Microsoft Entra device codes expire after 15 minutes |
| `Account is not connected in this app` on `/api/m365/select` | Check `GET /api/m365/status` for cached usernames and connect the account first |
| `Unable to find wstrust endpoint from MEX` | Do not use ROPC (username/password) with a personal MSA; use device-code flow with `AUTHORITY_TENANT=consumers` |
| `AADSTS65001` or HTTP `403` on `/me/chats` | For personal accounts, set `ENABLE_TEAMS=false` and omit `Chat.Read`; for enterprise tenants, ask the tenant admin to grant consent in Azure Portal |
| `/me` returns HTTP `200` but `emails_count=0` on a Gmail login alias | Sign in with an Outlook.com / Hotmail / Live mailbox; Microsoft Graph does not read Gmail inboxes |
| Cosmos DB `(Forbidden) Request originated from IP...` | Add the client IP to the Cosmos DB firewall allowlist and set `publicNetworkAccess` to `Enabled` |
| Dashboard stays on `Loading...` | Query `/api/health`; `status: "warming_up"` means the first Graph poll has not completed yet |

