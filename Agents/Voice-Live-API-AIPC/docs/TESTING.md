# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each verification gate in the repository proves, what every offline pytest module asserts, and what CI intentionally leaves untested.

## The four checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Deterministic pre-delivery gates | `.\.venv\Scripts\python.exe scripts\pre_delivery_check.py` | Windows Python 3.11-3.13 with `requirements-dev.txt`; no Azure credentials or device access | Source compilation (`app.py`, `src/`), zero secrets or private identifiers, 25 executable tool bodies with live-service markers, committed evidence integrity, bilingual README parity, and all 63 offline pytest assertions | Live Azure connectivity, microphone/camera hardware, or desktop mutations |
| Offline session dry run | `.\.venv\Scripts\python.exe -m scripts.preflight --mode voicelive --dry-run` | The same local `.venv`; no network | Voice Live `RequestSession` serializes cleanly and declares all 24 default tools | That your Foundry resource or credentials accept the session |
| Live backend and external smoke | `.\.venv\Scripts\python.exe -m scripts.preflight --mode voicelive` and `.\.venv\Scripts\python.exe -m scripts.smoke_tools` | Caller-owned `.env` credentials and internet access | Live Voice Live WebSocket `session.updated` acceptance of 24 tools; live responses from IANA tzdata, Open-Meteo, market quotes, RSS/WebIQ news, WebIQ search, and wallpaper image download | Long-term provider SLA or model quality benchmark |
| Packaged executable self-check | `.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean VoiceLiveAgent-dir.spec` then `dist\VoiceLiveAgent\VoiceLiveAgent.exe --self-check` | Windows + `requirements-dev.txt` | The frozen onedir executable passes all 17 non-mutating code/contract self-checks (`SELF_CHECK=PASS`), creates no runtime side effects, and bundles no credential files | Live GUI audio loop or hardware compatibility across all PCs |

## Pre-delivery gate scripts

`scripts/pre_delivery_check.py` compiles `src/` and `app.py`, then runs four deterministic scripts before `pytest -q`:

| Script | What it enforces |
|---|---|
| `scripts/audit_public_content.py` | Rejects `.env`, `.msal_token_cache.json`, `password`, `password.txt`, API keys, GitHub tokens, private keys, Azure resource IDs, non-placeholder `*.azure.com` hosts, private project terms, non-example emails, Windows user paths, and missing `.gitignore` rules |
| `scripts/demo_code_validator.py` | Parses `app.py` and `src/**/*.py` with `ast`; rejects `unittest.mock`, `faker`, unapproved `random`, and empty `@tool` bodies; verifies 25 `@tool` definitions, live-service markers across 6 tool modules, and `mock external data` prohibition in `scenario-manifest.json` |
| `scripts/validate_evidence.py` | Verifies `evidence/live-validation.json`, `evidence/publication-validation.json`, `evidence/scenario-screenshots.json`, and `scenario-manifest.json`: 24 accepted tools, `gpt-realtime` version `2025-08-28`, `6` passing smoke checks, workflow SHA-256, `17` packaged self-checks with `0` failures, and 4 scenario PNGs (dimensions, SHA-256, stripped metadata chunks, privacy flags, and absence of `.mp4` files) |
| `scripts/validate_readmes.py` | Verifies bilingual heading, code-fence, table-shape, and 6-image parity between `README.md` and `README-CN.md`, local links, required truth claims, `CUSTOMER-START-HERE.md` / `CUSTOMER-START-HERE-CN.md` parity, monorepo workflow assertions, architecture SVG labels (`1600x900`), and UI screenshot dimensions (`1136x739`) |

## Offline pytest suite

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

All 63 tests run locally with no Azure calls, microphone/camera capture, desktop mutation, or email transmission.

| Test file | Tests | What it asserts |
|---|---|---|
| `tests/test_confirmation.py` | 7 | Protected actions cannot execute in the issuing turn; confirmation binds to the exact argument digest; non-affirmative turns reject; an affirmative later turn executes once and blocks replay; only protected schemas expose `confirmation_token`; tokens expire after `120` seconds; a competing protected action is rejected while one is pending |
| `tests/test_contracts.py` | 13 | Default registry exposes 24 exact tools; runtime instructions enforce explicit language selection and stay English-only; model-facing prompts and schemas contain no CJK characters; Voice Live session uses `gpt-4o-transcribe`, `zh-CN`, and 24 tools; unknown tools and non-object JSON arguments fail closed; mail allowlist normalization and rejection; Tencent stock symbol mapping; wallpaper candidate URL ordering; PowrProf in-process power timeout helpers without `powercfg`; `%SystemRoot%`-anchored resolution for `calc.exe`, `powershell.exe`, and `taskkill.exe` |
| `tests/test_evidence_provenance.py` | 2 | `source_snapshot` is deterministic and excludes `evidence/publication-validation.json` and `dist/`; canonical SHA-256 hashing is independent of CRLF vs LF line endings |
| `tests/test_graph_cache_security.py` | 10 | Cache writes are atomic and ACL-restricted before replace; ACL errors keep the old cache intact; Windows `icacls` restriction preserves current-user access; insecure primary or fallback caches fail closed; valid fallback caches migrate through the secured writer and revalidate; SDDL accepts only current SID and `SYSTEM`; local built-in Administrator alias requires verified local machine identity; `whoami.exe` lookup ignores mutated `SystemRoot` |
| `tests/test_mail_security.py` | 4 | Boundary mail payloads (`200`-char subject, `100,000`-char body) pass; subjects over `200` chars, bodies over `100,000` chars, and UTF-8 bodies over `256` KiB raise `ValueError` before transport |
| `tests/test_public_tree.py` | 8 | No forbidden credential/log/build files exist; `requirements.txt` pins exact versions with `==`; `VERSION` (`1.1.0`), `pyproject.toml`, and `CHANGELOG.md` match; all JSON files are plain Git text (not LFS pointers); `.env.example` keeps `AZURE_OPENAI_IMAGE_DEPLOYMENT` empty; enabling it registers 25 English-only tools; `scenario-manifest.json` classifies every scenario; required entrypoints exist |
| `tests/test_self_check.py` | 2 | `app.py` `_self_check` contains no live or mutating calls (`signed_in_user`, `get_power_timeouts`, `_ensure_hibernate_visible`); `python app.py --self-check` exits `0`, writes `SELF_CHECK=PASS`, and creates no `logs/` directory |
| `tests/test_tool_redaction.py` | 4 | Argument summaries expose parameter names only (no values or confirmation tokens); coordinator events and logs redact sensitive errors, paths, and tokens; Voice Live user transcripts and camera vision answers log only character lengths, never raw text |
| `tests/test_wallpaper_security.py` | 13 | Redirects to loopback, link-local metadata, private RFC 1918, CGNAT, and IPv4-mapped IPv6 addresses fail closed; more than `5` redirects fail; non-image `Content-Type` and invalid magic bytes fail; public redirects download valid PNGs; mixed public/non-global DNS answers fail; `_PinnedHTTPSConnection` connects TCP to the validated IP with original hostname SNI; generated image URLs reuse the secure downloader |

## What CI does not test

GitHub Actions (`.github/workflows/voice-live-aipc-ci.yml`) runs on `windows-latest` across Python `3.11`, `3.12`, and `3.13` (`pre_delivery_check.py`, `pip check`, `pip_audit --local`) plus a Python `3.11` PyInstaller package build and packaged `--self-check`. It intentionally does not test:

- Live Azure Voice Live, direct Azure OpenAI Realtime, or Foundry Agent connections.
- Real microphone capture, speaker playback, or camera hardware.
- Windows volume, brightness, timezone, power-plan, or desktop wallpaper mutations.
- Live Microsoft Graph or SMTP email delivery.
