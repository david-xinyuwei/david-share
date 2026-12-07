# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page lists the offline checks that run in CI and locally, what each test class asserts, and what only a live Azure run can prove.

## The six offline checks

No Azure credentials, GPU, or live endpoint are required. All six commands run in GitHub Actions (`.github/workflows/managed-compute-private-endpoint-ci.yml`) on Ubuntu and Windows with Python 3.11 and 3.13; CI also builds `infra/main.bicep` with Azure CLI on Ubuntu.

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Bytecode compilation | `python -m compileall -q scripts tests` | Python 3.11+ standard library | every Python file under `scripts/` and `tests/` has valid syntax | runtime behavior against Azure |
| Unit tests | `python -m unittest discover -s tests -v` | Python 3.11+ standard library | 94 offline tests covering URL/DNS classification, probe contracts, create-only ACI submission, zero-PATCH public-access refusal guards, streaming load-test parsing, evidence lineage, bilingual back-translation checks, and rule-contract mutations | live Azure ARM or data-plane enforcement |
| Derived evidence sync | `python scripts/build_evidence.py --check` | Python 3.11+ standard library | `evidence/connectivity-run.json` and `evidence/cli-transcript.txt` match the checked-in `evidence/raw/*.json` files and current script SHA-256 digests | independent authentication of withheld raw Azure logs |
| Back-translation check | `python scripts/azure_translator_backtranslate.py --check` | Python 3.11+ standard library | `evidence/translator-back-translation.json` matches the 2026-09-04 Azure AI Translator baseline snapshot (`evidence/translator-source/`) with HTTP 200 receipts and zero numeric drift, and the current `README.md` and `README-CN.md` have zero numeric drift | live re-invocation of Azure AI Translator on refactored prose |
| Public-content audit | `python scripts/validate_repo.py --public-content-only` | Python 3.11+ standard library | no concrete UUID, non-example email, generated Foundry account name, concrete resource group, JWT, literal bearer credential, or live Azure AI endpoint appears in tracked text files | secret hygiene outside the repository |
| Repository gate | `python scripts/validate_repo.py` | Python 3.11+ standard library | required files, `.gitattributes`, UI image SHA-256 and dimensions, all 15 `RUN-001`..`RUN-015` rule checks, negative mutations, and `evidence/rule-results.json` synchronization all pass | live ETag enforcement or pod placement |

## Offline unit tests

```bash
python -m compileall -q scripts tests
python -m unittest discover -s tests -v
python scripts/build_evidence.py --check
python scripts/azure_translator_backtranslate.py --check
python scripts/validate_repo.py --public-content-only
python scripts/validate_repo.py
```

The 94 tests make no network calls. They feed the scripts representative ARM responses, Chat Completions payloads, SSE streams, and mutated evidence documents, and assert that both passing paths and fail-closed refusal paths behave as documented.

| Test class | File | Tests | What it asserts |
|---|---|---:|---|
| `AzureTranslatorBackTranslationTests` | [`tests/test_azure_translator_backtranslate.py`](../tests/test_azure_translator_backtranslate.py) | 7 | Chinese prose extraction skips fenced code; batching obeys item and character limits; numeric drift catches missing or added numbers and normalizes stage phrases; LF/CRLF hashes match; checked-in `evidence/translator-back-translation.json` validates cleanly; current README numeric drift fails closed even when the 2026-09-04 baseline snapshot hashes match |
| `EvidenceBuilderTests` | [`tests/test_build_evidence.py`](../tests/test_build_evidence.py) | 20 | checked-in raw observations form a valid 5-stage differential; generated CLI transcript retains required headers and stage lines; LF/CRLF hashes match; tampered HTTP statuses, leaked derived fingerprints, non-post-run timestamps, non-policy 403s, public DNS on private stages, duplicate or out-of-order scenarios, wrong run/model identities, false cleanup claims, and probe-source hash drift all raise `ValueError` |
| `LoadTestEndpointTests` | [`tests/test_load_test_endpoint.py`](../tests/test_load_test_endpoint.py) | 8 | SSE parser tracks first content/reasoning delta for TTFT and prefers `usage.completion_tokens` with event-count fallback; split chunks reassemble cleanly; level summaries compute p50/p95 and per-request/aggregate tok/s; request counts scale with concurrency; marker-line emission round-trips and rejects truncated logs; ACI load command embeds the exact script SHA-256 and concurrency arguments |
| `ProbeEndpointTests` | [`tests/test_probe_endpoint.py`](../tests/test_probe_endpoint.py) | 14 | private, public, and mixed IP classification; error and success summaries drop generated text and internal fields; non-Azure hosts, userinfo, non-443 ports, and query strings fail before authentication; non-policy 403s and non-`chat.completion` 200s fail; Entra JWT identity hashing omits raw tenant/subject claims; API key wins over Entra without invoking `az`; CLI `--output` writes sanitized JSON |
| `PublicNetworkAccessTests` | [`tests/test_set_public_network_access.py`](../tests/test_set_public_network_access.py) | 17 | latest stable `accounts` API version selection; only `Approved`+`Succeeded` `account`-group private endpoints count; missing PE, unconfirmed dedicated account, unstable provisioning state, and 7 invalid/stale private-probe variants perform zero `PATCH` calls; disable saves `priorState` and ETags and restore sends `If-Match`; async operations poll to completion and reject cross-host URLs and redirects; forged, incomplete (`prepared`), or concurrent/ABA ETag-changed restores fail closed |
| `SubmitPrivateAciProbeTests` | [`tests/test_submit_private_aci_probe.py`](../tests/test_submit_private_aci_probe.py) | 7 | container group payload requests a private IP and injects credentials only via `secureValue`; sanitized submit output strips credentials and commands; cross-subscription subnets fail; bootstrap executes the exact embedded probe bytes and computes SHA-256 inside the container; existing container groups are never updated; creation sends `If-None-Match: *` |
| `RepositoryValidatorTests` | [`tests/test_validate_repo.py`](../tests/test_validate_repo.py) | 21 | generated `RUN-001`..`RUN-015` rule document is valid; missing, duplicate, unknown, falsely N/A, forged-PASS, duplicate-check, absolute-path, parent-traversal, missing-path, and symlink-escape rule mutations fail closed; README quick-start stages, EN/CN reader flows, exemplar lock (`Meeting-Agent@f1c72653`), README mutations, UI evidence hash/dimension/source checks, and public-content secret/email scanners all behave as specified |

## What is not tested offline

- **Live Azure control-plane and data-plane behavior:** proving that your own Foundry resource blocks public traffic (`403`) and serves private traffic (`200`) requires running the live steps in [`docs/reproduction.md`](reproduction.md) against a dedicated non-production Foundry resource.
- **Post-run ETag `If-Match` enforcement and in-container hashing:** added after the `2026-08-31` run (`762b6978`) and verified by unit tests only (`LIVE_STATUS=NOT_RUN`).
- **API key (`api-key` header) live path:** unit-tested in `ProbeEndpointTests`; the `2026-08-31` and `2026-09-04` live runs used Microsoft Entra bearer tokens because `disableLocalAuth=true` was set on the test resource.
- **Bicep compilation locally without Azure CLI:** CI compiles `infra/main.bicep` with `az bicep build` on Ubuntu with Python 3.13; running only Python offline tests does not execute Bicep compilation.
