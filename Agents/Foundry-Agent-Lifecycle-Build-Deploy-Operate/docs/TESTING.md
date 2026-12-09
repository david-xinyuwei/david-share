# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in this folder proves, how to run it, what the offline test suite asserts, and what is not tested.

## The checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Root offline tests | `python -m unittest discover -s tests -v` | Python 3.11+ standard library only | folder and doc structure, Python syntax (`ast.parse`) across all 55 chapter `.py` files, ModelOps API-surface validation logic, Toolbox contract and image-size math, LRA evidence manifest SHA-256 and scenario/rule/trace parity, and root README number parity | live Azure Foundry API behavior, model answers, or LFS-backed JSON contents until pulled |
| ModelOps API-surface check | `python Foundry-Agent-ModelOps-Governance/scripts/validate_api_surface.py --check` | Python 3.9+ and Git LFS (`git lfs pull` for `data/api-surfaces.json`) | the 4 documented API surfaces have distinct operations across at least 3 SDK families and match `unified_context_specialized_operations` | runtime ARM or Foundry service availability |
| Toolbox demo static check | `python Foundry-Hosted-Agent-Toolbox-Demo/scripts/repo_check.py` | Python 3.11+ | all 51 required chapter files exist, Python files compile, manifest/env fields exist, and no obvious credential patterns appear | live Toolbox MCP invocation or Hosted Agent execution |
| Long-running resilience chapter suite | `python -m unittest discover -s Foundry-Long-Running-Agent-Resilience/tests -v` | Python 3.13 plus `Foundry-Long-Running-Agent-Resilience/demo-portal/requirements.txt` (`fastapi`) | chapter replay validators, portal orchestration mocks, rule-result regeneration (`RUN-001`–`RUN-015`), and observation-validator fail-closed checks | live Foundry container replacement or production SLA |
| Live chapter reproductions | See [Steps](../README.md#steps) and each chapter README | Azure subscription, Foundry project, `az login` / `azd`, Translator S1, or API keys depending on the chapter | real end-to-end execution against your own Azure resources | repeated-trial reliability or production SLA |

Measured on 2026-12-09 on a Windows VM with Python 3.13: 3 runs of the Toolbox demo static check took 0.30 s to 0.32 s.

## Root offline tests

```powershell
python -m unittest discover -s tests -v
```

The 21 tests in [`tests/test_offline.py`](../tests/test_offline.py) use only the Python standard library and make no network, Azure, or model calls. Measured on 2026-12-09 on a Windows VM with Python 3.13: 3 runs of the command above took 0.55 s to 1.27 s from start to exit, and unittest reported 0.17 s to 0.19 s.

| Test class | Tests | What it asserts |
|---|---|---|
| `ProjectStructureTests` | 5 | root uses exact filenames `README.md` and `README-CN.md`; all 4 chapter folders and their bilingual READMEs exist; `docs/EXPLANATION*.md` and `docs/TESTING*.md` exist and link back to their twin and root README; all 14 root BRK241 images are valid PNGs; every local image linked in the root READMEs exists |
| `PythonSyntaxTests` | 2 | every `.py` file across all 4 chapter folders (55 files) parses cleanly with `ast.parse`; `tests/test_offline.py` imports only Python standard-library modules |
| `ModelOpsGovernanceTests` | 3 | `validate_matrix()` in `Foundry-Agent-ModelOps-Governance/scripts/validate_api_surface.py` accepts a valid 4-surface matrix and rejects duplicate operations or wrong conclusions; chapter README anchors all 4 API surfaces and the `2026-06-07` verification date |
| `ToolboxAndImageLimitTests` | 4 | all 51 files declared in `Foundry-Hosted-Agent-Toolbox-Demo/scripts/repo_check.py` exist alongside key manifest fields; chapter README holds the measured `2026-05-09` latency and probe numbers; the base64 4/3 expansion plus ~220 B JSON overhead yields ~48 KB raw image limit and `max_body_kb=60` stays below it; Image Size Limit README holds the `65,661 B` / `65,725 B` cutoff, `2/9` vs `9/9`, and `8/8` `file_id` matrix |
| `LongRunningResilienceEvidenceTests` | 4 | `evidence/scenario-matrix.json` has 13 rows (11 `PASS`, 2 `NOT_VERIFIED`) with all 8 process/instance-loss scenarios passing; all 41 files in `evidence/manifest.json` exist with exact byte length and SHA-256; committed local/live/steering/approval traces match reported durations (`1.415 s`, `25.936 s`, `89.199 s`, `49.555 s`, `73.868 s`, `75.249 s`, `52.411 s`); all 15 rules `RUN-001`–`RUN-015` in `evidence/rule-results.json` are `PASS` |
| `ReadmeEvidenceParityTests` | 3 | all key numbers in root `README.md` and `README-CN.md` match their source docs and evidence files; `docs/EXPLANATION.md` and `docs/EXPLANATION_CN.md` retain all 14 `../images/*.png` references and BRK241 figures; the reported offline test count (`21`) matches actual discovered tests across all four top-level docs |

## What is not tested offline

- **Live Azure calls.** None of the 21 tests calls Microsoft Foundry, Azure OpenAI, Azure Translator S1, Bing grounding, or `azd`.
- **Git LFS pointer files.** Seven chapter data/media files (`Foundry-Agent-ModelOps-Governance/data/api-surfaces.json`, `Foundry-Agent-Service-Image-Size-Limit/data/test-results.json`, `Foundry-Agent-Service-Image-Size-Limit/data/agent-service-threshold.json`, `Foundry-Hosted-Agent-Toolbox-Demo/app/aoai-openapi-spec.json`, `Foundry-Hosted-Agent-Toolbox-Demo/examples/requests/*.json`, and `Foundry-Long-Running-Agent-Resilience/media/lra-interruption-demo-2x.mp4`) are stored via Git LFS; pull them with `git lfs pull` before running chapter scripts that parse those files directly.
- **Unverified preview boundaries.** In `Foundry-Long-Running-Agent-Resilience`, Windows graceful-shutdown handoff and steer-then-crash order remain `NOT_VERIFIED`; BRK241 customer figures (`80,000`, `33%`, `12x`, `100+`) and the on-stage Agent Optimizer score (`0.574` to `0.639`) are session-reported figures, not independently reproduced benchmarks.
