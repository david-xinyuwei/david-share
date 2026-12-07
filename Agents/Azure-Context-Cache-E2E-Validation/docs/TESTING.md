# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in this repository proves, what each test class asserts, and what is not tested offline.

## The five CI checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Bytecode compilation | `python -m compileall -q scripts tests` | Python only | every script and test file parses cleanly | runtime behavior against Azure |
| Offline unit suite | `python -m unittest discover -s tests -v` | Python only (12 PowerShell behavior tests additionally require 64-bit CPython 3.11 AMD64 on Windows and `pwsh`) | parser arithmetic and fail-closed rules, ARM binding contract, upstream Git blob lock verification, paired-prefix isolation and gate checks, public-boundary scanning, runner contract, and (on Windows CPython 3.11 AMD64) `-WhatIf` runner preflight behavior with fake `az` doubles | that an Azure subscription accepts the deployment or retains prefixes across days |
| Static authenticity gate | `python scripts/demo_code_validator.py` | Python only | `run_official_e2e.ps1`, `verify_upstream.py`, and `parse_demo_output.py` keep the real official path and contain no mock, `az login`, API-key, or `Start-Sleep` fallback | live API behavior |
| Public-content boundary scan | `python scripts/audit_public_content.py --extra ../../Agents/README.md --extra ../../.gitattributes` | Python only | no credentials, Azure UUIDs, resource IDs, work emails, local user paths, symlinks, reparse points, or unsupported file formats in the public tree | completeness of third-party redaction outside scanned files |
| Repository integrity gate | `python scripts/validate_repo.py` | Python only | required files exist, EN/CN README and method shapes match, local links resolve, SVG contracts hold, `UPSTREAM_LOCK.json` and `requirements-live-win-py311.lock` stay pinned, evidence SHA-256 and arithmetic recompute cleanly, and CI workflow actions remain commit-pinned and read-only | product-wide Context Cache retention or production SLA |

In CI (`.github/workflows/azure-context-cache-e2e-validation-ci.yml`), Windows + Python 3.11 also runs `python -m pip install --dry-run --require-hashes --only-binary=:all: -r requirements-live-win-py311.lock`, `python -m pip check`, and PowerShell syntax parsing of `scripts/run_official_e2e.ps1`.

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 58 tests call no live Azure service. On Python versions or operating systems other than 64-bit CPython 3.11 AMD64 on Windows, the 12 tests in `RunnerBehaviorTests` are skipped and the remaining 46 run.

| Test class | Tests | What it asserts |
|---|---:|---|
| `PairedPrefixEvidenceTests` (`tests/test_paired_prefix_evidence.py`) | 5 | `evidence/paired-prefix-follow-up.json` records equal-length isolated prefixes, independent `0 -> 2304` Warm transitions (`2513` input tokens), completed Verify after `> 24` h (`26.012` h, `2512` input tokens, `0` cached on both arms), and the predeclared verdict matrix; `markdown_shape` detects table drift; manifest hashing normalizes CRLF to LF |
| `PairedPrefixProbeTests` (`tests/test_paired_prefix_probe.py`) | 9 | `build_prefixes` produces equal-length prefixes differing within the first 1,024 bytes and rejects short prefixes (`< 4,000` bytes) and invalid `run-id` values; `valid_endpoint` requires `https://*.openai.azure.com`; `validate_warm_rows` requires independent miss-then-hit per arm; `read_rows` scopes by `run_id`; `validate_arm_documents` enforces linked-only container binding and endpoint parity; `require_private_output` rejects paths inside the public tree |
| `ParseDemoOutputTests` (`tests/test_parse_demo_output.py`) | 11 | `parse_rows` and `summarize` recompute full (`5/5`) and default-gate (`3/5`) warm hits from fixtures and reject zero hits, zero hit threshold, zero latency, HTTP/transport errors, non-zero demo exit, Python tracebacks, impossible cached token counts, inconsistent hit percentages, and missing call rows |
| `PublicBoundaryTests` (`tests/test_public_boundary.py`) | 6 | `audit_public_content.findings` allows safe placeholders and rejects Azure UUIDs, resource IDs, local user paths, work emails, OpenAI/GitHub/JWT/Azure storage secrets, invalid UTF-8, nested scripts named `audit_public_content.py`, and symlinks or Windows junctions |
| `RunnerBehaviorTests` (`tests/test_runner_behavior.py`) | 12 | Runs `scripts/run_official_e2e.ps1 -WhatIf` with a fake `az` executable on Windows CPython 3.11 AMD64: verifies read-only preflight, profile lease release, rejection of zero hit threshold, existing resource groups, unregistered providers, unregistered `OpenAI.ContextCacheAllowed`, unsupported regions, trailing periods, timeouts, concurrent profile leases, and workspace junctions |
| `RunnerContractTests` (`tests/test_runner_contract.py`) | 5 | `scripts/run_official_e2e.ps1` retains pinned upstream verification, independent parser and ARM validation, `SupportsShouldProcess`, bounded timeouts, unique run directories, and zero concrete UUIDs, and forbids `az login`, `feature register`, `--api-key`, `AOAI_API_KEY`, and `Start-Sleep` |
| `UpstreamLockTests` (`tests/test_upstream_lock.py`) | 5 | `UPSTREAM_LOCK.json` pins commit `7d1029a5e8b59b1805e70992c85ffe6798d2f47a` and all 25 Git blobs (including all 20 `demo/diffs/*.diff` files); `verify_upstream.py` accepts exact blob bytes, rejects hash mismatches, materializes verified bytes, and ignores dirty upstream worktree files |
| `ArmSummaryTests` (`tests/test_validate_arm_summary.py`) | 5 | `validate_arm_summary.validate` normalizes a complete `Succeeded` binding (`gpt-5.4` / `2026-03-05-contextcache`, 7-day TTL) and rejects failed deployments, missing outputs, mismatched `contextCacheContainerId`, and altered TTL |

## What is not tested offline

- **Live Azure control plane and quota.** Offline checks do not sign in to Azure, verify Private Preview registration in your subscription, or deploy `Microsoft.Storage/contextCaches` and Azure OpenAI resources.
- **Live data-plane cache retention.** Offline checks verify the arithmetic, hashes, and predeclared verdict matrix of the checked-in `2026-08-18` to `2026-08-24` observations; they do not send live Responses API requests or test newer service builds, regions, or models.
- **Azure Monitor container metrics rollout.** The `2026-08-23` `centralus` rollout gap (`BadRequest` / `ResourceTypeNotSupported`) was observed live and is not re-queried by offline tests.
