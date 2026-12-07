# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page describes what each check in this project verifies, what each offline test class asserts, how Git LFS files and private raw traces are handled, and what is not tested offline.

## Overview of checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline unit tests | `python -m unittest discover -s tests -v` | Python 3.10+ standard library only | project files and merged chapters are intact; all 11 Python scripts parse cleanly; pure sanity/statistics helpers work; `apim-policy-ptu-routing.xml` parses and enforces proactive threshold routing, non-buffered streaming, and 429 retry; KQL and Bicep assets define expected alerts; JSON / Git LFS pointers are valid; README headline numbers match detail pages | that live Azure OpenAI, WebIQ, or APIM endpoints accept requests |
| Section 3.5 number verifier | `python scripts/verify_luna_readme_numbers.py outputs/ docs/RESULTS.md docs/RESULTS_CN.md` | Python 3.10+ and the local git-ignored `outputs/benchmark_luna_knowledge_qa_2026*.json` traces from a live run | every latency, token, retry, and permutation-test value in Section 3.5 matches the saved raw JSON files | anything about runs whose raw JSON files are absent |
| Live grounding and migration benchmarks | `python scripts/benchmark_websearch_guardrails.py ...` and `python scripts/benchmark_luna_knowledge_qa.py ...` | Azure OpenAI deployments, packages in `requirements.txt`, optional `WEBIQ_API_KEY` | live TTFT, TPOT, E2E latency, cache hits, and search trigger behavior in your own subscription and region | performance in other regions or under different pool load |
| PTU rate-limit header and routing check | `python scripts/stress_test_tpm_utilization.py ...` and `ptu-monitor-server` | Azure OpenAI PTU or PAYGO deployment, optional Node.js 18+ and Application Insights | rate-limit header presence under concurrent load, utilization calculation, and proxy PTU-to-PAYGO switching | APIM policy execution until the policy XML is applied to an APIM API operation |

## Offline tests

Run from `Agents/AOAI-Model-Migration-Benchmark`:

```powershell
python -m unittest discover -s tests -v
```

The 14 tests require no Azure credentials, no network access, and no third-party Python packages.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestProjectStructureAndChapters` | 4 | required root docs, images, scripts, and `data/README.md` exist and are non-empty; both merged chapter subfolders (`AOAI-Priority-Processing-Benchmark/` and `gpt4o-to-gpt51-migration/`) retain all expected files; `ptu-monitoring/` and `ptu-monitor-server/` assets exist; root `apim-policy-ptu-routing.xml` matches `ptu-monitoring/apim-policy-ptu-routing.xml` byte for byte |
| `TestPythonScriptsSyntaxAndFunctions` | 4 | all 11 Python scripts (10 under `scripts/` and 1 in `AOAI-Priority-Processing-Benchmark/scripts/`) parse with `ast.parse`; `benchmark_websearch_guardrails.py` defines the 5 benchmarked models, 3 queries, and 12-section `GUARDRAILS` prompt; the 5 knowledge-Q&A sanity checkers in `benchmark_luna_knowledge_qa.py` accept valid answers and reject malformed ones in AST isolation; `verify_luna_readme_numbers.py` computes `pct`, `permutation_p`, and `cells()` correctly while filtering warmup, failed, and `auth_seconds > 0.5` rows |
| `TestApimPolicyAndMonitoringAssets` | 2 | `apim-policy-ptu-routing.xml` parses with `xml.etree.ElementTree`, routes on `{{ptu-routing-threshold}}` between `paygo-backend` and `ptu-backend`, retries once on HTTP 429 with `buffer-response="false"`, caches `ptu-utilization` for 60 seconds, and emits `PTU Utilization` in namespace `AOAI-PTU`; `ptu-monitoring/kql-queries.kql` contains all 7 numbered queries and `ptu-monitoring/infra/ptu-monitoring.bicep` sets the 80% / 95% thresholds and diagnostic/alert resources |
| `TestDataFilesAndGitLfsHandling` | 2 | `data/README.md` documents the 4 `outputs/*.json` patterns; chapter JSON files (`AOAI-Priority-Processing-Benchmark/data/*.json`, `gpt4o-to-gpt51-migration/benchmark_results.json`) and `ptu-monitor-server/package*.json` are either valid JSON or valid Git LFS pointers (`version https://git-lfs.github.com/spec/v1`, SHA-256 `oid`, positive `size`) |
| `TestEvidenceNumberParity` | 2 | monthly TCO arithmetic (`$19,500`, `$27,000`, `$98,000`) and TPM utilization percentages (`6.78%`, `1.36%`) match the published tables; headline benchmark numbers in `README.md` and `README-CN.md` appear in `docs/RESULTS.md` and the two chapter READMEs |

## Git LFS files and private raw data

- **Public repository boundary (`data/README.md`).** Raw per-request JSON traces from the March, June, and September 2026 root runs are kept out of the public repository to avoid publishing customer-specific traces. Running the benchmark scripts writes new JSON traces under `outputs/` (git-ignored).
- **Git LFS pointers.** In a clone without `git lfs pull`, the chapter JSON files under `AOAI-Priority-Processing-Benchmark/data/` and `gpt4o-to-gpt51-migration/benchmark_results.json`, as well as `ptu-monitor-server/package.json` and `package-lock.json`, appear as ~130-byte LFS pointer files. The offline test suite validates pointer integrity when pointers are present and parses JSON directly when LFS objects are pulled.

## What is not tested offline

- Live API compatibility with current Azure OpenAI, Microsoft Foundry, and Microsoft WebIQ endpoints.
- Actual PTU deployment rate-limit header behavior (the 30 March 2026 validation ran against PAYGO `gpt-5.4-nano`, where `AzureOpenAIProvisionedManagedUtilizationV2` returns no data by design).
- End-to-end Bicep deployment (`ptu-monitoring/deploy.sh`), APIM runtime expression compilation, and Node.js `ptu-monitor-server` HTTP execution.
- Answer quality beyond the lightweight sanity checks documented in [`docs/RESULTS.md`](RESULTS.md).
