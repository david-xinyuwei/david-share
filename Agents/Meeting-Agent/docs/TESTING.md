# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page records what each automated check in `Agents/Meeting-Agent` runs, what it proves, and what remains outside offline verification.

## The check suites

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Static send-safety audit | `python scripts/audit_no_send.py` | Python only | No SMTP client, Graph `sendMail`, Outlook `.Send`, send route, or UI Send click exists in `src/`, `scripts/`, `ui/src/`, or `ui/server/` | Runtime Outlook client policy or user actions inside New Outlook |
| Public-content sanitization audit | `python scripts/audit_public_content.py` | Python only | Tracked public text files contain no leaked API keys, tokens, private paths, non-example email addresses, Azure resource IDs, or private project terms, and `.gitignore` ignores `password.txt` | Privacy compliance of customer-supplied meeting transcripts at runtime |
| Evidence integrity validator | `python scripts/validate_evidence.py` | Python with `Pillow` | `evidence/outlook-draft-probe.json`, `evidence/aoai-live-validation.json`, `evidence/meeting-agent-demo-video.json`, and `evidence/aoai-runtime-differential.json` match on-disk image/video bytes, dimensions, hashes, and internal assertions | That a live Azure endpoint or New Outlook installation works on the current host |
| Committed sample-run validator | `python scripts/validate_sample_runs.py` | Installed `meeting-agent` package | Both committed `test-fixture` sample runs (`product-planning`, `operations-review`) match source JSONL event counts, SHA-256 digests, valid `MeetingAnalysis` JSON, and `X-Unsent: 1` EML headers/attachments | Live Azure OpenAI model quality or availability |
| Bilingual README validator | `python scripts/validate_readmes.py` | Python with `Pillow` | `README.md` and `README-CN.md` match line count, heading hierarchy, code fences, table shapes, required images, video URL, sample-run SHA-256 tables, local links, and required scope claims | Live cloud deployment state |
| Pre-delivery structure gate | `python scripts/pre_delivery_check.py` | Python with `PyYAML` | Exact pinned dependencies, package metadata, customer launcher scripts, demo media sizes, `ui/package.json` scripts, English-only code comments, and CI workflow invariants | Production SLA or model benchmark quality |
| Python unit and contract tests | `pytest` | Python 3.11+ with `requirements-dev.txt` and `pip install -e .` | Event schema, session ordering/idempotency, Azure v1 Responses contract, deterministic artifact generation, EML draft handoff, hosted invocation API/stream stages, CLI locking, and customer packaging | Live cloud Responses API calls or live `olk.exe` launch |
| Lint and packaging checks | `ruff check src tests scripts main.py`, `pip-audit -r requirements.txt --progress-spinner off`, `python -m build --wheel`, `python -m pip check` | Dev tools from `requirements-dev.txt` | Code style/import hygiene, dependency vulnerability scan, wheel buildability, and environment dependency consistency | Functional correctness of cloud services |
| Web UI and BFF tests | `cd ui && npm ci --no-audit --no-fund && npm test && npm run build && npm run test:e2e && npm audit --omit=dev --audit-level=high` | Node.js 22+, Playwright Chromium, installed Python backend | Input conversion, loopback BFF routing, path-traversal rejection, TypeScript and Vite production builds, desktop/mobile browser E2E against the fixture-backed test harness, and production dependency audit | Multi-user cloud hosting or live Azure OpenAI output quality |

## Python automated tests

Install development dependencies and the editable package first, then run the suite from `Agents/Meeting-Agent`:

```bash
python -m pip install -r requirements-dev.txt
python -m pip install -e .
pytest
```

All 10 test modules run offline without network access, Azure credentials, or New Outlook. Mocked Responses clients and static `test-fixture` analyses under `tests/` exercise the full local pipeline deterministically.

| Test module | Test functions | What it asserts |
|---|---:|---|
| `tests/test_models.py` | 23 | Accepts every declared `MeetingEvent` field and all 4 event kinds; rejects empty IDs, negative sequences, timezone-naive timestamps, unknown fields, missing visual payloads, `data:` or multiline `image_uri`, and blank `MeetingAnalysis` fields |
| `tests/test_session.py` | 3 | Orders out-of-order events deterministically, ignores identical duplicates, rejects `event_id` reuse with changed content, excludes partial transcripts, and saves LF line endings |
| `tests/test_azure_analyzer.py` | 10 | Builds `/openai/v1/` base URL, rejects non-HTTPS endpoints, requires `AZURE_OPENAI_API_KEY`, passes `MeetingAnalysis` with `store=False` and `reasoning={"effort": "medium"}`, streams real `response.output_text.delta` chunks, wraps network errors, normalizes multiline text, requires `transcript.final`, and enforces the character limit |
| `tests/test_artifacts.py` | 4 | Generates nonblank `1280x720` mind-map PNG, `1280x720` six-card SVG, Mermaid mindmap source, and editable 6-slide PPTX with LF text endings; preserves existing files on atomic write failure; wraps/clips CJK labels by display width; routes lower connectors between card rows |
| `tests/test_draft.py` | 6 | Builds `X-Unsent: 1` MIME EML with inline PNG and 2 attachments (`mind-map.png`, `meeting-summary.pptx`), supports zero or multiple recipients, blocks recipient header injection, reports missing `olk.exe` or non-Windows host cleanly, and writes LF `evidence.json` |
| `tests/test_hosted_pipeline.py` | 3 | Generates unique `run_id` folders with source hash prefixes, writes verified artifacts and `X-Unsent: 1` EML under session home, and emits streaming stage events (`accepted`, `analysis_started`, `model_delta`, `analysis_ready`, `mind_map_ready`, `presentation_ready`, `complete`) only after each artifact exists on disk |
| `tests/test_hosted_api.py` | 6 | Verifies `/invocations` and `/invocations_stream` HTTP 200 NDJSON responses, rejects non-Azure analyzer overrides (HTTP 503), rejects unknown fields (HTTP 422), enforces the 5,000-event cap, and rejects non-integer `PORT` values |
| `tests/test_cli.py` | 5 | Builds traceable outputs with distinct hashes for two inputs, forwards multiple `--recipient` flags, reports missing files without tracebacks, rejects concurrent builds to the same output directory via `.meeting-agent.lock`, and hides any `--analyzer` flag |
| `tests/test_cross_input.py` | 2 | Confirms the committed `product-planning` and `operations-review` fixtures differ materially in title, summary, and mind map, and verifies `StaticFixtureAnalyzer` returns the supplied object |
| `tests/test_customer_package.py` | 1 | Confirms `scripts/build_customer_package.py` excludes `tests/` while keeping the Foundry Portal docs and all 7 Portal evidence images |

Total Python test cases collected by `pytest`: 63.

## Static audits and evidence validators

Run all 6 scripts from `Agents/Meeting-Agent` before delivering changes:

```bash
python scripts/audit_no_send.py
python scripts/audit_public_content.py
python scripts/validate_evidence.py
python scripts/validate_sample_runs.py
python scripts/validate_readmes.py
python scripts/pre_delivery_check.py
```

Each script exits `0` with a `PASS:` summary line and fails fast with a non-zero exit code on any drift. In GitHub Actions (`.github/workflows/meeting-agent-ci.yml`), these 6 scripts plus `ruff`, `pytest`, `pip-audit`, `python -m build --wheel`, and `python -m pip check` run on Ubuntu and Windows across Python 3.11, 3.12, and 3.13.

## What is not tested offline

- **Live Azure OpenAI calls**: key authentication against an Azure OpenAI resource (`disableLocalAuth=false`), real GPT-5.4 response quality, and quota/latency behavior. Sanitized historical live evidence is recorded in [evidence/aoai-live-validation.json](../evidence/aoai-live-validation.json) and [evidence/aoai-runtime-differential.json](../evidence/aoai-runtime-differential.json).
- **Live Foundry Managed Agent deployment**: Portal or `azd` provisioning of `true-meeting-managed-agent`, Entra ID and `AgenticIdentityToken` exchange, Toolbox MCP skill resolution, and Hand Sandbox capacity. Sanitized evidence is in [managed-agent/evidence/managed-live-westus2/kimi-v6-runtime-validation.json](../managed-agent/evidence/managed-live-westus2/kimi-v6-runtime-validation.json).
- **Live New Outlook window launch**: starting `olk.exe` on Windows 11 and inspecting the interactive compose window. Sanitized Windows probe evidence is in [evidence/outlook-draft-probe.json](../evidence/outlook-draft-probe.json).
- **Audio and screen capture**: microphone ASR and desktop capture belong to external adapters outside this repository.
