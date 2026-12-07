# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page records what each check in `Agents/M365-Morning-Sweep` proves, how the offline tests run without M365 or Azure credentials, and what is not tested in this public folder.

## The two checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3.10+ standard library only (no `msal`, no `morning_sweep.py`, no network) | `live_server.py` parses cleanly and keeps its default constants, 13 route handlers, and fallback HTML; `get_data_hash`, `_delegated_scopes`, `_channel_model`, config persistence, and Basic Auth / POST-limit / non-interactive error paths behave as documented; all 5 auth screenshots have valid PNG/JPEG headers; key README numbers match `live_server.py` and `docs/EXPLANATION.md` | That live Microsoft Graph, Entra ID, or Azure OpenAI calls succeed, or that private companion modules work together |
| Live Graph smoke test | `python morning_sweep.py --login --smoke-test --hours 24` | Companion private repo (`david-xinyuwei/M365-Morning-Sweep`), `requirements.txt`, Entra ID app registration, and an M365 or personal Microsoft account | Interactive device-code login and Graph read access succeed and return item counts without printing message bodies | Azure OpenAI briefing quality, Cosmos DB persistence, or Foundry IQ retrieval |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 24 tests in `tests/test_offline.py` make no network calls and require no third-party Python packages. To execute helper functions and HTTP handlers in `live_server.py` while keeping the workspace untouched, the test loader injects minimal in-memory stubs for `msal` and `morning_sweep`, restores the working directory after `live_server.py`'s module-level `os.chdir`, redirects `.m365_connection.json` into a temporary directory, and drives `Handler.do_GET` and `Handler.do_POST` over `io.BytesIO` buffers without binding a socket.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestLiveServerAstAndConstants` | 4 | `live_server.py` parses with `ast.parse` and defines all 14 top-level helpers and `Handler` methods; default constants (`PORT=8088`, `AUTH_USER=admin`, `AUTH_PASS=changeme`, `POLL_INTERVAL=15`, `EMAIL_HOURS=168`, `MAX_POST_BODY=1048576`, consumer tenant `9188040d-6c67-4c5b-b112-36a304b66dad`, refresh range `1..720`, `2025-04-01-preview`, `max_completion_tokens=500`, HTTP `202`), all 13 route branches, `public_paths`, and fallback `DASHBOARD_HTML` (`10000` ms polling) match the source |
| `TestPureHelpersAndAuthProfiles` | 8 | `get_data_hash` is deterministic, reacts to subject changes and the first 50 characters of chat `lastMessagePreview`, ignores changes past character 50, and falls back to chat `id`; `_delegated_scopes` returns 6 scopes without `Chat.Read` for `personal` (even if `enable_teams=True`) and 7 scopes for `enterprise` (6 when `enable_teams=False`); `_channel_model` marks `teams` unavailable on personal accounts; `_apply_m365_runtime_config` and `_persist_m365_expected_account` write and clear `.m365_connection.json` in a temp dir; `_current_m365_status` distinguishes `disconnected` vs `app_only`; `_select_m365_account` and `_disconnect_m365_account` handle empty/missing cache cleanly |
| `TestHttpHandlersOffline` | 9 | `GET /api/health` is public and transitions from `warming_up` to `ok`; `GET /api/schema` is public and lists all 13 endpoints (2 public, 11 Basic Auth) including `POST /api/m365/select` plus the core briefing schema keys; protected GET/POST routes return HTTP 401 with `Basic realm="Morning Sweep"`; `GET /` with valid Basic Auth returns embedded `DASHBOARD_HTML`; `POST /api/m365/connect/start` returns `admin_configuration_required` with 5 env vars and 4 permissions for `app-only` and rejects unsupported profiles, missing `CLIENT_ID`, or invalid emails with HTTP 400; `POST /api/send-mail` enforces `MAX_POST_BODY` and required fields (`to`, `subject`, `body`); `_get_graph_token_for_web_action` fails without triggering interactive login when no cache exists; unknown `connect/status` IDs return HTTP 404 |
| `TestAssetsAndEvidenceParity` | 3 | All 5 screenshots in `images/graph-auth-flow/` exist and start with a valid PNG or JPEG signature (`01` and `02` store JPEG bytes under `.png` names; `04`, `05`, and `06` are PNG); the README pair and all 4 `docs/` pages exist, are non-empty, and Chinese docs link back to both `../README-CN.md` and `../README.md`; key numeric evidence in `README.md` and `README-CN.md` matches `live_server.py` and `docs/EXPLANATION.md` |

## What is not tested here

- **Live Microsoft Graph / Entra ID flows**: actual device-code sign-in, token refresh, `/me/messages`, `/me/calendarView`, `/me/chats`, and `/me/sendMail` require real credentials and were last recorded on `2026-06-01` (see [`EXPLANATION.md`](EXPLANATION.md)).
- **Private companion modules**: `morning_sweep.py`, `dashboard.html`, `data_layer.py`, and `setup_infra.py` live in the private repository [david-xinyuwei/M365-Morning-Sweep](https://github.com/david-xinyuwei/M365-Morning-Sweep) and are not executed by these offline tests.
- **Azure OpenAI, AI Search, Cosmos DB, and Foundry IQ**: `POST /api/optimize-draft`, `GET /api/insights`, and background LLM analysis are not called during offline runs.
