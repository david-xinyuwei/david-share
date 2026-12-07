# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each offline check and unit test class verifies, how to run the full CI suite locally without Azure access, what the live checks cover, and what has not been tested.

## The eight CI checks

The workflow [`.github/workflows/azure-gpu-hours-monitoring-ci.yml`](../../../.github/workflows/azure-gpu-hours-monitoring-ci.yml) runs these eight commands on Ubuntu and Windows with Python 3.10 and 3.12 (`CHECK_MONOREPO_LINKS=1`, `PYTHONDONTWRITEBYTECODE=1`):

| Check | Command | Proves | Does not prove |
|---|---|---|---|
| Python bytecode compile | `python -m compileall -q vm examples tools tests` | every Python file under `vm/`, `examples/`, `tools/` and `tests/` parses cleanly | runtime behavior on Azure |
| Offline unit tests | `python -m unittest discover -s tests -v` | all 126 offline tests across collector, KQL views, client, shell scripts, workbook, evidence, SOP-68 rule catalog and public-content guards pass | live Azure API responses or multi-GPU telemetry |
| Evidence verification | `python tools/build_evidence.py --check` | committed `evidence/measurements.json` matches fresh Python recomputation of raw rows, KQL parity and `configure-2` setup receipts | unmeasured hardware or fleet scale |
| Rule catalog check | `python tools/build_rule_results.py --check` | `evidence/rule-results.json` matches a fresh evaluation of applicable SOP-68 run rules with valid repo-relative evidence paths | runtime reliability beyond recorded runs |
| README render check | `python tools/build_readme.py --check` | every generated block in `README.md`, `README_CN.md`, `VALIDATION.md` and `VALIDATION_CN.md` matches evidence and scripts | prose accuracy outside generated blocks |
| Workbook template check | `python tools/build_workbook.py --check` | `azure/workbook.json` matches a fresh build from `kql/` and `azure/workbook/` | portal rendering in another region |
| Figure ledger check | `python tools/draw_diagrams.py --check` | every figure in `images/` matches its SHA-256 entry in `images/SOURCES.json` | visual legibility on every screen |
| Public-content audit | `python tools/check_repo.py` | relative links, anchors, reader heading order, table width limits, top-level inventory, bilingual generated numbers and private-content guards pass | semantic translation quality |

## Offline tests

Install the reference client dependencies (Python 3.10 or newer) and run the suite with no Azure sign-in or network calls:

```bash
pip install -r examples/requirements.txt
python -m unittest discover -s tests -v
```

All 126 tests run locally against recorded fixtures, real `dcgmi dmon` samples and stand-in `az`/`curl` binaries:

| Test class | Tests | What it asserts |
|---|---|---|
| `test_auth.AuthScriptTests` | 8 | `create-query-identity.sh` creates an app registration, service principal, workspace-only `Log Analytics Reader` role and mode-600 credential file without printing the secret; reruns reuse existing credentials; `-r` appends a rotated secret; ambiguous display names stop before changes; `query-gpu-hours.sh` exchanges client credentials and returns rows, exiting 4 on HTTP 401, 5 on HTTP 403 and 1 on missing keys |
| `test_auth.PythonCredentialTests` | 2 | `examples/gpu_hours_client.py` parses `gpu-hours.query.env` into a `ClientSecretCredential` and rejects incomplete credential files |
| `test_collector.ParseTests` | 4 | `vm/gpu_collector.py` skips `dcgmi dmon` headers, parses `N/A` profiling samples, parses all 9 fields and ignores unrelated lines; sampling interval is 10,000 ms across the 9 configured field IDs |
| `test_collector.AggregateTests` | 5 | per-minute averaging skips missing samples, produces nulls on empty minutes, reads only `AZUREML_RUN_ID` from `/proc/<pid>/environ`, avoids marking failed `nvidia-smi` process queries as idle and raises when GPU inventory fails |
| `test_collector.ContractTests` | 2 | collector JSON fields and types match `azure/dcr-rule.json` stream declarations and `scripts/setup-workspace.sh` table columns; the rule reads `/var/log/gpumon/*.json` and outputs `Custom-GpuMetrics_CL` |
| `test_configure.ConfigureTests` | 16 | `scripts/configure.sh`, `scripts/offboard-vm.sh` and `scripts/remove-workspace.sh` against a stand-in `az`: preflight mutates nothing; full run handles Flexible scale sets, parallel onboarding, single CLI extension install, CRLF env files and reader grants; not-ready VMs stop unless `SKIP_NOT_READY_VMS=1`; Uniform scale sets fail; missing rows, wrong resource groups or partial query errors exit 3; foreign DCE associations are preserved; removal defaults to dry run and never deletes the resource group |
| `test_evidence.SemanticsTests` | 5 | UTC minute bucketing matches KQL; allocated, busy, effective and idle GPU-hours follow definitions; shared minutes split 1/N across Linux owners; multi-GPU counts multiply allocated hours; minute classes distinguish idle, held, partial and full |
| `test_evidence.JobSemanticsTests` | 3 | shared GPU-minutes split across `RunId` values, resolving first submitter and latest status; KQL/Python mismatches, field mismatches and `NaN` values fail closed |
| `test_evidence.SetupRunTests` | 19 | `configure-2` console, receipt timings, source SHA-256 hashes, row counts, rerun reuse, offboard preservation and coverage-aware views pass; tampering with any of them fails with `SETUP_EVIDENCE` |
| `test_evidence.FailClosedTests` | 6 | `tools/build_evidence.py --check` passes; tampered rows trigger `HASH_MISMATCH`; contract heartbeat mismatches, KQL mismatches and `NaN` values fail; public JSONL rows hold no timestamps, resource IDs or GPU UUIDs |
| `test_public_content.ReadmeTests` | 14 | generated blocks in README and VALIDATION are refresh-clean; `check_repo.py` passes; heading order, required customer commands, settings, exit codes, variable hygiene, measured run entries, VALIDATION sections, image inventory, official Azure icon SHA-256 ledger and retired-file removals all pass |
| `test_public_content.GuardTests` | 6 | private names, GUIDs, accounts, IPs, dates, collapsed blocks, retired filenames, SHA-256-hashed private tokens, bilingual generated number mismatches, wrong heading order and tables wider than 4 columns are rejected |
| `test_rules.RuleResultTests` | 10 | `tools/build_rule_results.py --check` passes with no `FAIL` rule; mutation tests reject missing, duplicate or unknown rules, forged `PASS`, unjustified `N/A`, absolute or parent-escaping evidence paths and missing evidence files |
| `test_scripts.ScriptTests` | 5 | all shell scripts use LF line endings, strict mode (`set -euo pipefail`) and valid bash syntax; `dcr-rule.json` keeps one workspace placeholder; AML diagnostic settings use resource-specific tables; referenced repo files exist |
| `test_scripts.StorageTests` | 2 | all `.json` files are real JSON rather than Git LFS pointers and are excluded from LFS filtering |
| `test_views.ViewTests` | 7 | all 8 views exist in `kql/`, share identical `let` defaults, sum `per_vm` in `summary`, avoid hardcoded time ranges, join `AzureActivity` and `AmlRunStatusChangedEvent` by `RunId`, split shared minutes by `1.0 / RunCount` and treat missing telemetry as `UnknownGpuHours` rather than idle |
| `test_views.ClientTests` | 4 | `examples/gpu_hours_client.py` replaces single `let` lines, rejects missing defaults or unknown views, sends `(start, end)` as `timespan` and raises on `PartialError` |
| `test_workbook.WorkbookTests` | 8 | `azure/workbook.json` is current, embeds built panels, binds every KQL view to workbook parameters, fails when bindings break, exposes coverage tiles, gates job views behind job-tracking detection and loads operational panels from `azure/workbook/` |

## Live checks

These checks require an Azure subscription and are documented with full inputs, outputs and boundaries in [VALIDATION.md](../VALIDATION.md):

- `./scripts/configure.sh -c gpu-hours.env -p` — read-only preflight across target VMs.
- `./scripts/configure.sh -c gpu-hours.env -v` — read-only verification that every VM is sending rows into `GpuMetrics_CL`.
- `./scripts/query-gpu-hours.sh -c gpu-hours.query.env -q kql/summary.kql -t P1D` and `python examples/gpu_hours_client.py` — live query verification through Entra ID app registration or `DefaultAzureCredential`.
- `./tests/load/run-load.sh -g "$VM_RG" -n "$VM_NAME" -u <user>` — synthetic GPU load on a VM with PyTorch (remove test accounts afterwards with `-x`).

## What has not been tested

- GPU VMs with more than one GPU (for example 8-GPU nodes) and multi-VM or Flexible scale-set rollouts on live Azure (scale-set listing and parallel onboarding ran only against a stand-in `az` in `tests/test_configure.py`).
- NVIDIA MIG instances, DCGM 4.x, Azure Private Link and sovereign clouds.
- More than one Entra submitter account in `per_submitter`.
- Azure Cloud Shell as the operator shell (measured runs executed from Git Bash on Windows with Azure CLI 2.88.0).
- Managed-identity live queries from inside Azure, certificate credentials and federated workload credentials (only client-secret app-registration sign-in was live-tested in `auth-1`).
- Delay from VM start to first `Heartbeat` on a VM that already had the Azure Monitor Agent installed.
