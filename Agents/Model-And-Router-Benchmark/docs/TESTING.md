# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each offline check in this repository proves, how the root unit tests and the full repository gate relate, which component suites run under the gate, and what is not tested offline.

## The offline checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Root offline unit tests | `python -m unittest discover -s tests -v` | Python only (standard library) | public-boundary redaction rules fail closed on private identifiers, deployed hostnames, live endpoints and password tables; root README structure, bilingual parity and local links pass; `RUN-001` through `RUN-015` rule semantics derive status from checks | live Azure OpenAI behavior or component report freshness |
| Full repository gate | `python scripts/validate_repo.py` | Python 3.10+, `requirements.txt` (`openai==3.10.0`, `azure-identity==1.25.3`), Git LFS objects pulled | layout, public boundary, reader and bilingual contracts, local links, redaction contracts, Python AST syntax across every `.py` file, de-identification numeric parity across 60,808 numeric values, all 289 unit tests (18 root + 271 across 5 component folders), full-text hash verifiers, generated report `--check` builders, and `evidence/rule-results.json` parity | live model latency, quota, or availability in your subscription |
| Clean-tree drift check (CI) | `git diff --exit-code -- Agents/Model-And-Router-Benchmark` | Git working tree after `validate_repo.py` | the gate runs read-only and leaves no generated-file drift | anything outside the tracked repository tree |

## Root offline tests

```bash
python -m unittest discover -s tests -v
```

The 18 tests in `tests/test_repository_gate.py` make no network or Azure calls. Each negative test mutates one invariant in a temporary directory and asserts that `scripts/validate_repo.py` raises `GateError`.

| Test class | Tests | What it asserts |
|---|---:|---|
| `PublicBoundaryGate` | 8 | clean text and `YOUR-ENDPOINT` placeholders pass; private identifiers in text or file paths, published password tables, deployed hostnames and live endpoint hosts fail closed; the tracked project tree passes |
| `ReaderAndBilingualContract` | 7 | current `README.md` and `README-CN.md` pass; removing a badge, reordering H2 sections, dropping `max_retries=0`, introducing a numeric drift or a link-target drift, or adding a broken local link each fail closed |
| `RuleResultSemantics` | 3 | applicable rule status is derived from checks; a rule with zero checks fails; a non-applicable rule carries status `N/A` and a non-empty reason |

## Component suites run by `scripts/validate_repo.py`

In addition to the 18 root tests, `python scripts/validate_repo.py` executes 271 offline unit tests across the 5 component folders plus deterministic evidence verifiers and report builders:

| Component folder | Test files | Tests | Additional gate commands run by `validate_repo.py` |
|---|---:|---:|---|
| [`scenario-model-benchmark/`](../scenario-model-benchmark/README.md) | 3 | 19 | `scripts/verify_fulltext.py` (748-cell hash and withheld-cell check) |
| [`model-router-validation/`](../model-router-validation/README.md) | 4 | 39 | `scripts/build_router_readme.py --check`, `scripts/validate_router_readme.py`, `scripts/verify_router_fulltext.py` |
| [`throughput-recalibration/`](../throughput-recalibration/README.md) | 3 | 21 | `scripts/build_followup_report.py --check` |
| [`production-readiness/`](../production-readiness/README.md) | 2 | 21 | `scripts/build_readiness_report.py --check` |
| [`live-benchmark-console/`](../live-benchmark-console/README.md) | 4 | 171 | `scripts/build_replay_pack.py --check` |

It also runs `python scripts/build_deid_manifest.py --check`, which compares 60,808 numeric leaves across 17 de-identified evidence files against the pinned baseline commit in `evidence/baseline-blobs.json` with 0 mismatches.

## What is not tested offline

- **Live Azure OpenAI inference:** no offline check sends a request to Azure OpenAI or creates a cloud resource. Live runs require your own Azure subscription, deployments and Entra ID permissions, as documented in each study README.
- **Future service latency or routing probabilities:** offline checks prove that published tables, CSVs and hashes agree with the retained 2026-09-09 to 2026-10-03 records; they do not guarantee future model latency, retirement dates or router choices.
- **Hosted deployment or API Management gateway:** this repository publishes no hosted console instance, endpoint or credential, and the reference APIM policy XML was neither deployed nor executed by CI.
