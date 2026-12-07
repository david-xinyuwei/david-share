# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page says what each offline check proves, what the 215 tests in `tests/` assert, what requires live Azure resources, and what has not been tested.

## The five offline checks

The [CI workflow](../../../.github/workflows/agent-sandbox-hosting-ci.yml) runs all five commands on Ubuntu and Windows with Python 3.12 and no Azure credentials:

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Rebuild measurements | `python tools/build_measurements.py --check` | Python 3.10+ | every run record in `evidence/runs/` matches its SHA-256 in `evidence/runs/INDEX.json`, arithmetic and timeline invariants hold, and `evidence/measurements.json` equals a fresh build (206 metrics) | that live Azure latency matches the 2026-09-22 to 2026-10-18 runs |
| Re-render four pages | `python tools/render_docs.py --check` | Python 3.10+ | every generated table and inline `<!--v:...-->` metric across `README.md`, `README_CN.md`, `VALIDATION.md` and `VALIDATION_CN.md` equals a fresh render | that hand-written prose is complete |
| Check diagrams and icons | `python tools/build_diagrams.py --check` | Python 3.10+ | both architecture SVG/PNG pairs (4 figures) and all 8 Microsoft Azure icons match `images/SOURCES.json` hashes and dimensions | visual readability on every screen |
| Validate four pages | `python tools/validate_docs.py` | Python 3.10+ and `bash` | all 13 page rules pass: headings, 5-path tables, canonical claims and run order, run-section parts, relative links, bilingual image and number parity, Steps command safety, `bash -n` syntax, and private-content guards | that cloud deployment commands succeed in a fresh subscription |
| Offline test suite | `python -m pytest -q` | Python 3.10+ and `requirements-dev.txt` | all 215 tests in `tests/` pass, including deliberate guard-break checks and mocked live-tool failure handling | live Azure API behavior or quota availability |

Run all five from `Agents/Azure-Agent-Sandbox-Hosting`:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python tools/build_measurements.py --check
python tools/render_docs.py --check
python tools/build_diagrams.py --check
python tools/validate_docs.py
python -m pytest -q
```

On Windows, activate with `.venv\Scripts\activate` instead of `. .venv/bin/activate`, and keep Git Bash (`bash`) on `PATH` so `bash -n` checks LF blocks without WSL line-ending errors.

## Offline pytest suite

`python -m pytest -q` runs 215 tests without Azure, the Azure SDK, or network calls:

| Test file | Tests | What it asserts |
|---|---|---|
| [`tests/test_evidence.py`](../tests/test_evidence.py) | 43 | `evidence/measurements.json` equals a fresh rebuild; path A medians match raw runs and composite medians are not sums of column medians; path D cached vs fresh-node splits, capacity limits (5 per node, 12 total), refusals and different-session recovery boundary hold; even samples emit no median; tampered run files, unindexed files, invalid durations (`NaN`, `inf`, negative, bool, string), reversed C resume timelines, impossible paired D pod times, forgotten code words and E hugepage-capacity drift all raise `BuildError` |
| [`tests/test_guards.py`](../tests/test_guards.py) | 58 | deliberate one-at-a-time breaks fail each guard in `tools/validate_docs.py`: removed or extra README headings, missing paths in the isolation table, retired same-container or preview claims, missing `ResponsesHostServer`, drifted upstream letter mappings or selectable-compute text, tables placed before Input, missing Boundary parts, missing or reordered runs, single-language number edits or swapped cell values, broken links, wide diagrams (`> 900` px), literal subscription IDs, measurement tools in deployment Steps, `set -e` / `exit` in Steps, broken bash syntax, missing venv activation, unconfirmed or grouped `az group delete`, and private-content leaks |
| [`tests/test_pages.py`](../tests/test_pages.py) | 29 | all four pages equal a fresh render and rendering is idempotent; runs are grouped A–E then ascending date; all 13 `validate_docs.py` rules pass on committed pages; figures match `images/SOURCES.json` dimensions; headline numbers exist and every `<!--v:...-->` key is in `measurements.json`; comparison table wrapping preserves columns, rows, identifiers and numbers round-trip; unknown generated blocks or inline keys raise `RenderError` |
| [`tests/test_tools.py`](../tests/test_tools.py) | 85 | all 14 scripts under `tools/` print `--help` and exit 0 without Azure SDKs; failed diagram renders preserve existing PNGs; `check_isolation.py` evaluates saved pod/node fixtures and fails closed on denied, empty or timed-out kernel reads; `aca_sandbox.py` and `measure_aca.py` validate settings (exit 2), reject empty answers, wait for port 8080, check state across resume and distinguish `full` vs `novolume`; `measure_responses.py` matches recorded prompts, refreshes tokens per phase, fails on any failed phase or pod-read/delete error and saves error reports; `measure_e2b.py`, `e2b_agent.py`, `measure_code_interpreter.py`, `measure_sessions.py` and `measure_c.py` verify state growth, cleanup, refusal handling and exit codes against offline fakes |

## Live measurement and isolation tools

Commands that call Azure, Kubernetes or an E2B VM live in [`VALIDATION.md`](../VALIDATION.md#tests-and-offline-checks):

- `tools/aca_sandbox.py`, `tools/measure_aca.py` (path A)
- `tools/measure_responses.py`, `tools/measure_sessions.py` (paths B and D)
- `tools/measure_c.py`, `tools/check_isolation.py` without `--pods-json` (paths C and D)
- `tools/measure_e2b.py`, `tools/e2b_agent.py`, `tools/measure_code_interpreter.py` (path E)

These tools create, stop, suspend or delete cloud resources and require explicit owner approval before running.

## What has not been tested

- Re-running the full parameterized [Steps](../README.md#steps) sequence end to end in a fresh Azure subscription after repository assembly (original historical runs produced the retained records; `--help` and offline logic are tested).
- Regions other than East US 2 and Azure Cloud Shell as the operator shell.
- Deleting a sandbox or session to verify post-delete storage persistence across all five paths.
- Host or pod loss injection on paths A and B (neither service exposes an injection API), exact idle reclaim timing on B (status was read once after the wait), and whole-VM or OS-disk loss on path E.
- Foundry-governed agents calling an ACA sandbox per task, D latency under concurrency with free capacity, E2B Bring Your Own Cloud / private cloud, and the E2B Azure Terraform scale-set replacement from a fresh disk.
