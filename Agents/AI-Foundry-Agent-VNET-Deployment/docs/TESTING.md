# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in this folder proves, how to run the offline tests, what each test class asserts, and what is not tested offline.

## The checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3.11+ standard library only | folder and doc structure, shell script contracts and embedded Python syntax (`ast.parse`), exact quota-matching and private-IP logic, chapter RBAC/Policy JSON validity, and evidence-number parity between the READMEs and source files | that Azure accepts the Bicep template, RBAC role assignments, or Assistants API calls |
| BYO VNET deployment | `./scripts/deploy.sh --region <region> --name <name> --resource-group <rg> --template-dir <dir>` | Azure CLI, `az login`, registered resource providers, cloned `foundry-samples` template 15, sufficient model quota | pre-flight exact quota match (`OpenAI.<sku>.<model>`), resource group creation, and Bicep deployment of the VNet, Foundry account, CapabilityHost, 4 Private Endpoints, and 6 Private DNS Zones | Agent API reachability from inside the VNet |
| In-VNet verification | `./scripts/verify.sh --resource-group <rg> --vnet-name <vnet> --account-name <account>` | Existing BYO VNET deployment, Azure CLI, and valid OpenAI Contributor role assignment (see known script issue below) | jumpbox VM deployment in `pe-subnet`, private DNS resolution (`192.168.x.x`), Managed Identity token acquisition, and Agent creation/deletion via Private Link | control-plane rate limits under high concurrency or production SLA |
| Cleanup and purge | `./scripts/cleanup.sh --resource-group <rg> --account-name <account> --region <region>` | Existing resource group and Azure CLI | resource group deletion plus soft-deleted Cognitive Services account purge so the delegated subnet can be reused | immediate completion of asynchronous resource group deletion |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 17 tests in [`tests/test_offline.py`](../tests/test_offline.py) use only the Python standard library and make no network, Azure, or model calls. Measured on 2026-12-09 on a Windows VM with Python 3.13: 3 runs of `python -m unittest discover -s tests` took 0.41 s to 0.58 s from start to exit, and unittest reported 0.03 s to 0.19 s.

| Test class | Tests | What it asserts |
|---|---|---|
| `ProjectStructureTests` | 4 | root keeps exact filenames `README.md` and `README-CN.md`; `AI-Agent-Private-Endpoint/` holds `readme.md`, `README-CN.md`, and all 23 valid PNG screenshots; `docs/GUIDE*.md` and `docs/TESTING*.md` exist and link back to their language twin and root README; every local image embedded in the root READMEs exists and is a valid PNG |
| `ScriptContractTests` | 6 | `scripts/deploy.sh`, `scripts/verify.sh`, and `scripts/cleanup.sh` exist, are non-empty, start with `#!/bin/bash`, enable `set -e`, and have balanced shell blocks (`if`/`fi`, `case`/`esac`, `do`/`done`); embedded Python snippets in `deploy.sh` and `verify.sh` parse cleanly with `ast.parse`; required flags, defaults, 8 resource providers, validation errors, and cleanup purge commands stay intact; `tests/test_offline.py` imports only Python standard-library modules |
| `LogicAndChapterConfigTests` | 3 | exact quota match `OpenAI.<sku>.<model>` excludes `gpt-4o-mini` and `gpt-4o-finetune` when checking `gpt-4o`; private-IP prefix detection classifies `192.168.1.8`, `192.168.1.9`, `172.16.0.4`, and `10.1.0.5` as `PRIVATE` and public IPs as `PUBLIC`; `role.json` (6 `Actions`, 14 `NotActions`, 3 `DataActions`), the Azure Policy `policyRule` (`effect: deny`), and `allowedModels` in `AI-Agent-Private-Endpoint/readme.md` are valid JSON |
| `EvidenceParityTests` | 4 | `docs/GUIDE.md` and `docs/GUIDE_CN.md` preserve all 4 drill outputs, subnet classes, rate-limit numbers, and template references; every key number in root `README.md` and `README-CN.md` appears verbatim in the project's source files; the documented test count (`17`) matches actual discovered tests across all four top-level docs; `AI-Agent-Private-Endpoint/` bilingual READMEs keep their network hardening parameters intact |

## Known issues in existing scripts left unchanged

The existing scripts and merged chapter folder are preserved untouched to avoid breaking external references:

- **`scripts/verify.sh` line 77**: `--role "<resource-id>"` is a redacted placeholder where `Cognitive Services OpenAI Contributor` (or its role definition ID) belongs. Before running `verify.sh` live, replace `<resource-id>` locally or assign `Cognitive Services OpenAI Contributor` at the Foundry account scope.
- **`scripts/deploy.sh` lines 150–151**: the post-deployment next-steps echo omits `--account-name` from `./verify.sh` and names `./test_agent.sh`, which is not in this folder. Use the `./scripts/verify.sh` command in [Steps](../README.md#steps).
- **`AI-Agent-Private-Endpoint/readme.md`**: left unchanged; its Azure Policy example checks `Microsoft.CognitiveServices/accounts/deployments/model.name` while showing comma-joined parameter strings `["gpt-4.1,2025-04-14", "gpt-4.1-mini,2025-04-14"]`. Verify your target Azure Policy field name against live Azure Policy evaluation before deploying to production.

## What is not tested offline

- **Live Azure execution.** None of the 17 tests calls Azure Resource Manager, deploys Bicep templates, creates VMs, or calls the Foundry Assistants API.
- **Current regional and preview changes.** All regional whitelists (`18` Class A regions as of `2026-06-03`), tool-support rows (as of `2026-05-26` / `2026-06-05`), Managed VNET preview errors, and rate-limit observations reflect the work recorded as of the first commit (`2026-06-15`).
- **Bash execution on Windows.** Shell syntax checks validate shebangs, block keyword balance, contract strings, and embedded Python AST without invoking a live `bash` process.
