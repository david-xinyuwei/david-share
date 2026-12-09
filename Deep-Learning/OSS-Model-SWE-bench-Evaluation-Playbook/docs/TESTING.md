# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in this repository proves, how to run the offline checks locally, what each `unittest` class asserts, and what is not covered by offline tests.

## The checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Python syntax check | `python3 -m py_compile scripts/*.py tests/*.py` | Python `3.12` | every Python script and test module compiles cleanly | runtime behavior or endpoint compatibility |
| Shell syntax check | `bash -n scripts/setup_environment.sh scripts/run_generation.sh scripts/run_official_harness.sh scripts/run_scored_canary.sh` | `bash` | all four shell wrappers parse without syntax errors | Docker or upstream `mini-swe-agent` execution |
| Repository validation | `python3 scripts/validate_repo.py .` | Python `3.12` | required files exist, bilingual README parity (H2 count, code blocks, URLs, numbers, inline code, images), valid local links, no forbidden paths/secrets/UUIDs, `1280x720` PNG assets, pinned `mini-swe-agent==2.4.6` and `Pillow==12.3.0`, pinned SWE-bench commit `f7bbbb2ccdf479001d6467c9e34af59e44a840f9`, endpoint mode coverage, parity markers, and no hardware or customer coupling in runtime code | live provider connectivity or SWE-bench scores |
| Offline unit tests | `python3 -m unittest discover -s tests -v` | Linux `x86_64`, Python `3.12`, `PyYAML`, `Pillow`, `bash`, DejaVu Sans font | deterministic behavior of dispute freezing, parity contract comparison, manifest sharding, prediction validation, config auditing, report merging, asset hashing, preflight HTTP handling, shell wrappers, diagram reproducibility, and README-to-YAML evidence parity | live Azure Foundry or GPU VM calls, real Docker grading, or model accuracy |
| Dependency audit (CI, report only) | `pip-audit -r requirements-lock.txt --progress-spinner off` | `pip-audit==2.10.1` and network access (runs in GitHub Actions with `continue-on-error: true`) | the CI log lists the known advisories for the packages pinned in `requirements-lock.txt`; the job does not fail on them, because the lock records the environment of the measured runs | that the pinned packages are free of known vulnerabilities, or runtime compatibility with unpinned packages |

## Running locally

On a Linux `x86_64` host (or Ubuntu in WSL with LF line endings on `scripts/*.sh`), run both `Makefile` targets:

```bash
make validate
make test
```

`make validate` ends with:

```text
REPO_VALIDATION=PASS h2=4 code_blocks=21 image=1280x720
```

`make test` runs `python3 -m unittest discover -s tests -v` and ends with:

```text
Ran 58 tests in <n>s

OK
```

## Offline test classes

The `58` tests in `tests/` make no external network calls, no Azure calls, and no Docker runs (the preflight HTTP tests start a local `127.0.0.1` mock server inside the test process).

| Module | Test class | Tests | What it asserts |
|---|---|---|---|
| `tests/test_frozen_disputes.py` | `FrozenDisputeTests` | `9` | `build_dispute_manifest.py` freezes both directions of Pass/Not-Pass disagreements (`REFERENCE_PASS_CANDIDATE_NOT` and `CANDIDATE_PASS_REFERENCE_NOT`) and refuses overwrite; `finalize_frozen_disputes.py` replaces every frozen dispute once, fails closed on partial subsets, overlapping shards, incomplete coverage, or stale metadata, handles `0` disputes without retest reports, and reproduces the `6`-case / `4`-dispute offline example (`50.0%`) |
| `tests/test_parity_contract.py` | `ParityContractTests` | `10` | `compare_run_contracts.py` classifies `MODEL_AND_METHOD_ALIGNED`, `FINETUNING_METHOD_ALIGNED`, `MODEL_SELECTION_METHOD_ALIGNED`, `METHOD_ALIGNED` (unverified identity hash), and `ADAPTED_RUN` (exit `3` until `--accept-adapted`); fails closed with exit `4` on model revision, sampling, partition, or finetuning platform drift; rejects `context_length` below `required_context_tokens` with exit `1` (`PARITY_CONTRACT_INVALID`) |
| `tests/test_shard_manifest.py` | `ShardManifestTests` | `3` | `shard_instance_manifest.py` splits manifests into balanced disjoint shards preserving exact union, produces order-independent shards, and fails closed on duplicate instance IDs |
| `tests/test_validation_tools.py` | `ValidationToolTests` | `36` | validates `validate_predictions.py`, `audit_effective_configs.py`, `merge_official_reports.py`, `swebench_outcomes.py`, `hash_assets.py`, `provider_compat.py`, `preflight_provider.py`, `run_generation.sh`, and `run_official_harness.sh`; verifies byte-identical PNG regeneration for `swebench_workflow.png`, `swebench_roles.png`, and `mimo_swebench_result.png`; checks arithmetic closure of `live-azure-gpu-vm-mimo-v25-pro-full500.yaml` (`360 + 112 = 472`, `472 + 27 + 1 = 500`, `72.00%`); verifies claim boundaries in all sealed `examples/live-*.yaml` files and confirms both `README.md` and `README-CN.md` match the sealed YAML numbers, sparse-checkout commands, and four Azure profiles |

## What is not tested offline

- **Live model endpoints.** `preflight_provider.py` is tested against a loopback HTTP handler; live calls to Azure GPU VM (SGLang/vLLM), AI Foundry OSS Serverless, AI Foundry / Fireworks, or AI Foundry Managed Compute are not executed in CI.
- **Real `mini-swe-agent` and Docker grading.** `run_generation.sh` and `run_official_harness.sh` tests substitute fake `docker` and `python` binaries to verify CLI flags, environment isolation, non-empty directory guards, and secret exclusion from `argv`; actual container execution and official test grading require a Linux Docker host (`120GB` disk, `16GB` RAM, `8` cores).
- **Native Windows execution.** The playbook targets Linux `x86_64` (matching GitHub Actions `ubuntu-latest`). Running `unittest` on native Windows fails the `11` shell-wrapper tests (POSIX `bash` paths) and the `3` diagram parity tests (Linux DejaVu Sans font path `/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf`).
