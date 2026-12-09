# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each verification layer in this project proves, how to run the offline test suite, what each test class asserts, and what is not covered offline.

## Verification layers

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3.11+ (optional `requirements-docs.txt` for Markdown table tests; Git Bash and PowerShell 7 for shell failure-path tests) | dataset SHA-256 and policy labels, split isolation, counterfactual label changes, client request/error/concurrency behavior, parity and calibration math, report-table alignment, script AST syntax, and README-to-evidence numeric parity | that a GPU host trains a model or that `llama-server` runs on your laptop |
| Diagram and preview link check | `python -B scripts\render_diagrams.py --preview` | `requirements-docs.txt` (`Pillow`, `markdown-it-py`) | every bilingual guide link and anchor resolves locally and preview HTML renders cleanly | runtime model accuracy or speed |
| Fixed-model probability diagnostic | `python scripts\calibration_boundary.py --runs <runs> --data data\contoso\final --sizes 0.8b --recipes r2-C --out <new-dir>` | Python only + saved GPU `rows.json` | recomputes ECE, Brier and 95% case-group intervals on saved logits without touching weights or `T` | performance on unseen real-world customer data |
| Local single-question evaluation | `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\run_engine_eval.ps1 -Model <gguf> -Label r2c-kev-0.8b-Q8_0-cpu -SingleQuestion -OutRoot <new-dir> -Port 8118` | Windows ARM64/x64, PowerShell 7, `llama.cpp b11935`, fine-tuned GGUF | live single-question accuracy, median latency, peak working set, and ECE on the target CPU | cloud training reproducibility or multi-client concurrency |
| Cloud x86-64 concurrency test | `python scripts\run_concurrency_capacity.py --engine <llama-server.exe> --model <gguf> --data data\contoso\final --out <new-dir>` | Windows x64, `llama.cpp b11935` x64, calibrated GGUF | multi-slot concurrency throughput, latency, working set, commit charge and timeout threshold on the tested machine | Snapdragon laptop concurrency or memory exhaustion ceiling |
| GPU training and public baseline | `bash scripts/remote_setup.sh`, `bash scripts/remote_public_baseline.sh`, `bash scripts/remote_round2.sh 0.8b C` | Ubuntu 24.04 Linux host with NVIDIA GPU (tested on H100 NVL), CUDA 12.8, Hugging Face access | end-to-end Kev fine-tuning, temperature calibration, public transfer-v4 retention, and GGUF export | customer production blind acceptance |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The offline suite runs 70 tests across two files without calling Azure, starting `llama-server`, or downloading models. Tests in `BilingualDocumentationTests` skip cleanly if `markdown-it-py` is not installed; shell failure-path tests skip if Bash or PowerShell 7 is absent; evidence checks in `tests/test_offline.py` skip cleanly if an evidence file is an unhydrated Git LFS pointer. Measured on 2026-12-09 on a Windows VM with Python 3.13: 3 runs of `python -m unittest discover -s tests` passed all 70 tests and took 27.8 s to 30.0 s from start to exit (unittest reported 26.8 s to 28.2 s).

### `tests/test_data_and_scoring.py` (61 tests)

| Test class | Tests | What it asserts |
|---|---|---|
| `PipelineCompletionTests` | 3 | missing evaluation inputs, failed `kev.compare` steps, and failed `Q8_0` / `Q4_K_M` quantizations return non-zero exit codes and never emit `PIPELINE_DONE` or `EXPORT_DONE` |
| `EngineRunnerTests` | 3 | `scripts/run_engine_eval.ps1` rejects pre-existing output folders before starting the server, defaults to `-SingleQuestion` while preserving `-SingleQuestion:$false`, and blocks completion when three-question parity input is missing or fails |
| `DataTests` | 6 | every file in `data/contoso/final/manifest.json` matches its SHA-256, record count and question count; every non-long label equals `scripts/vendor_policy.py`; long-history labels follow H1/H2/H3 clauses and controls; no `_meta.group` crosses train/calib/dev/test/ood splits; `policy_*` files change only `instructions`; every counterfactual variant flips at least one label |
| `RequestTests` | 8 | `scripts/systemone_client.py` refuses to overwrite existing output directories, strips `label` and `_meta` from outbound requests, measures each single-question request separately, keeps timeouts and invalid probabilities in the accuracy denominator, matches `calibration_boundary.py` ECE/Brier math, preserves raw request/response on single calls, and maintains record order and throughput fields under `--concurrency` |
| `ReportLayoutTests` | 17 | `calibration_table()`, `overview_blocks()`, `report_sources()`, `saved_request_examples()`, `record_request_tables()`, `peak_working_set_cell()`, `single_question_tables()`, `capacity_table()`, `summarize_results.py` and `summarize_engine.py` recompute tables from raw files, reject missing/external sources, reject split slot context or wrong device architecture, and keep unrun cells visible |
| `BilingualDocumentationTests` | 15 | delivered detail guides match recomputed record and calibration tables without prohibited inferences; archived `docs/RESULTS.md` / `docs/RESULTS_CN.md` and `文档/` pairs match table counts, numeric cells, code blocks, model-composition statements, C bash syntax, and `README.md` reference H2 layout; vendor icon and diagram hashes match `images/vendor/sources.json` and `images/provenance.json` |
| `ScoringTests` | 9 | `scripts/parity.py` reports 1.0 agreement on identical rows and detects one altered choice; `scripts/temperature_whatif.py` reproduces Kev's released Brier `0.6413`; `scripts/calibration_boundary.py` preserves argmax across temperatures, validates grouped bootstrap and rejects partial campaigns; `summarize_results.py` paired bootstrap rejects missing/duplicate questions and produces valid 95% bounds |

### `tests/test_offline.py` (9 tests)

| Test class | Tests | What it asserts |
|---|---|---|
| `EvidenceParityTests` | 4 | every headline figure in `README.md` and `README_CN.md` for training accuracy (0.8B and 4B), Snapdragon single-question evaluation (2,949 requests, accuracy, median ms, ECE, 2,585 MiB peak), cloud x86-64 concurrency tiers (1–32), and long-history evaluation (7 refused, 206/459, 44.9%, 26,395 ms, 5,060 MiB) matches the saved JSON evidence files |
| `ScriptAndPolicyTests` | 3 | every `.py` script under `scripts/` parses cleanly via `ast.parse`; `vendor_policy.support_labels()` flips `queue` from `onsite_repair` (US) to `depot_repair` (SG) on the documented Premium Care 3Y example; `data/contoso/final/manifest.json` record counts (`3,832`, `4,038`, `160`) match both READMEs |
| `DocumentationParityTests` | 2 | `docs/RESULTS.md`, `docs/RESULTS_CN.md`, `docs/TESTING.md` and `docs/TESTING_CN.md` exist and link back to their language twin and matching root README; the three 2026-11-02 single-question raw examples match the reported question IDs and predictions |

## What is not tested offline

- **Live GPU training and GGUF export**: requires an NVIDIA GPU host with CUDA 12.8 and Hugging Face access (see [Steps 3–4](../README.md#3-set-up-the-gpu-host-and-verify-the-public-baseline)).
- **Live `llama-server` inference and memory**: mocked HTTP responses in `RequestTests` verify client scoring and failure handling, not GGUF loading or CPU latency.
- **Uncollected hardware and scenarios**: 6 of 7 Snapdragon single-question configurations, Snapdragon single-question concurrency, 4B round-2 C training, multiple random seeds, Hexagon NPU, sustained thermal/battery runs, and blind customer production data were not run.
