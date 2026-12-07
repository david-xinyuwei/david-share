# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page lists every automated check in this repository, what each check proves, how to run it locally, and what requires a live Azure subscription.

## The four checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline `unittest` suite | `python -m unittest discover -s tests -v` | Python standard library only | job-contract validation, SKU mappings, fail-closed config/override refusal paths, isolated upload snapshots, both source-patch transforms, and parity between `evidence/` files and README figures | Azure API acceptance, GPU availability, or model convergence |
| Full `pytest` suite | `python -m pytest tests -q` | `requirements-dev.txt` (no Azure credentials or GPU) | all 8 `unittest` checks plus 90 contract, JSONL, snapshot isolation, partial-upload recovery, credential, CLI and patch refusal tests using an in-memory SDK fake | live Foundry authentication, ACR image builds, or cluster capacity |
| Source compilation and deterministic repo gate | `python -m compileall -q scripts tools patches tests docker/verify_stack.py` and `python scripts/validate_repo.py` | Python only | every Python file compiles cleanly, all 23 required files and 13 screenshots exist, bilingual README structure matches, all 14 step rows match `evidence/training-metrics.jsonl`, quota arithmetic and 12 upstream hashes match lineage, and Dockerfile pins the recorded base digest | live cloud behavior or multi-node scalability |
| Consolidated Dockerfile lint (CI) | `docker buildx build --check --file docker/Dockerfile .` | Docker Buildx | Dockerfile syntax and build rules pass static checks | GPU execution (`torch.cuda.is_available()` runs only on a GPU node) |

## Standard-library offline tests (`tests/test_offline.py`)

```bash
python -m unittest discover -s tests -v
```

These 8 tests require no third-party packages, no Azure credentials and no network access.

| Test class | Tests | What it asserts |
|---|---|---|
| `JobContractTests` | 3 | `configs/foundry-job.example.json` passes placeholder mode and fails live mode; `configs/foundry-job.schema.json` SKU enums match `SKU_TO_INSTANCE_TYPE` and `SKU_TO_GPUS_PER_NODE`; `build_contract` produces the NC96ads Ray contract; `:latest` images and Hydra `+` override prefixes are rejected |
| `PreflightAndSnapshotTests` | 2 | `build_preflight_report` returns `PREFLIGHT_PASS` with empty `sideEffects` on a 12-file layout; `create_upload_snapshot` isolates uploads from source edits and detects snapshot tampering; `validate_jsonl` rejects prompts without a `user` turn |
| `PatchTransformTests` | 1 | `add_fsdp2_set_guard` and `make_temperature_div_out_of_place` are idempotent, produce valid Python, and refuse non-standalone `.div_(temperature)` expressions |
| `EvidenceParityTests` | 2 | `evidence/sdk-demo-runs.jsonl`, `evidence/compute-quota.jsonl`, `evidence/training-metrics.jsonl`, `evidence/validation-baseline.json`, `evidence/input-manifest.jsonl` and `evidence/image-build.json` match every aggregate figure (`1399.53` s, `3.34%`, `1575.99` s, `2.27%`, `26.7`–`27.8` GB, `6.08%`–`6.37%`, `0.05565`–`0.05726`, `270`/`62` rows) quoted in `README.md` and `README-CN.md` |

## Full `pytest` suite (`tests/`)

```bash
python -m pytest tests -q
```

| Test file | Coverage |
|---|---|
| `tests/test_job_contract.py` | Foundry project endpoint regex parity with JSON Schema, ARM ID formats, SKU-to-GPU consistency, digest validation, Hydra `+` refusal, and override completeness |
| `tests/test_preflight.py` | JSONL schema validation, blank-line and missing-user refusal, 12-file manifest drift detection, symlink/junction refusal (skipped where OS directory symlinks are unavailable), and snapshot mutation checks |
| `tests/test_submit_job.py` | In-memory SDK fake covering `validate` vs `submit`, isolated snapshot upload, pre-RPC evidence persistence, partial dataset upload recovery, uncertain submit timeout recovery, `--tenant-id` fail-closed constraint, and cleanup warning preservation |
| `tests/test_transforms.py` | Anchor uniqueness, indentation preservation, idempotency, compilation, and non-standalone refusal for both `verl` patches |
| `tests/test_offline.py` | Standard-library `unittest` suite described above (auto-collected by `pytest`) |

## What is not tested offline

- Fetching the access-controlled upstream sample `microsoft-foundry/custom-code-training` at commit `018d095f508280efce9e79c4b19fc941d7361b30` (requires an authorized GitHub identity).
- Building `docker/Dockerfile` in Azure Container Registry as a single combined task (`evidence/image-build.json` records four executed layers; the combined file has not been rebuilt as one ACR task).
- Live Azure Machine Learning quota headroom, backend GPU capacity in a target region, `AIProjectClient` authentication, Ray startup, and GPU execution.
