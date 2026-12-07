# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each offline check of the repository verifies, which commands run in CI, what each test class asserts, and what is not tested offline.

## The five offline checks

Every command below runs from `Deep-Learning/Speculative-Decoding` with Python 3.10 or newer and only the Python standard library. No GPU, network access, credentials or model download is required.

| Check | Command | Proves | Does not prove |
|---|---|---|---|
| Top-level offline suite | `python -m unittest discover -s tests -v` | pure helper functions, held-out prompt JSONL counts and hashes, request-example hashes, recomputation parity between saved JSON summaries and the 4 numbered results in `README.md` and `README_CN.md`, and both experiment report gates | fresh GPU serving, live training or answer regrading |
| Inference comparison report gate | `python experiments/20260906-qwen38/validate_report.py` | `data/summary.json` matches recomputation from `data/groups.json`, run/stage durations and source hashes match `evidence/run.json`, all 4 generated README blocks (`DECISION_TABLE`, `RESULT_TABLE`, `LATENCY_TABLE`, `COUNTEREXAMPLE`) match recomputed tables, result figure SHA-256 values and links resolve, retired claims and terms stay absent, and `evidence/files.json` matches every published file | full-dataset stage F (not executed) or statistical noninferiority |
| Inference comparison refusal tests | `python -m unittest discover -s experiments/20260906-qwen38 -p "test_*.py" -v` | injected defects in evidence JSON, source snapshots, request payloads, generated tables, badges, launch flags, anchor links, result figures and retired terms are each rejected with a specific error | runtime GPU behavior or engine kernel timing |
| Adaptation report gate | `python experiments/20260909-drafter-adaptation/validate_report.py` | `data/summary.json` matches recomputation from per-request Round 3–6 records, paired bootstrap runs only on byte-identical target completions, training log windows match saved histories, public JSON/JSONL/log files contain no private IPs/UUIDs/paths, generated README blocks (`ADAPTATION_TABLE`, `TRAINING_LOSS`) and verbatim `train_drafter.py` loss excerpts match, and `evidence/files.json` matches every published file | medical answer correctness (not graded) or thinking-mode adaptation gain (unverified) |
| Adaptation refusal tests | `python -m unittest discover -s experiments/20260909-drafter-adaptation -p "test_*.py" -v` | injected drift in agreement hits, vLLM token/throughput records, degeneration gate verdicts, Round 5 repeat ranges, Round 6 per-block gains, thinking-mode empty-text detection, private-marker scans, training histories and README tables is rejected | training convergence from random initialization or cross-GPU transfer |

The workflow `.github/workflows/speculative-decoding-ci.yml` runs the four experiment checks on `ubuntu-latest` and `windows-latest` with Python 3.10 and 3.12.

## Top-level offline tests (`tests/test_offline.py`)

```bash
python -m unittest discover -s tests -v
```

Expected ending:

```text
Ran 14 tests in <n>s

OK
```

| Test class | Tests | What it asserts |
|---|---|---|
| `PureFunctionTests` | 4 | `leading_correct_count` and `repetition_statistics` in `draft_metrics.py` (including rejecting `ngram_size <= 0`); UTC `Z` timestamp parsing in `experiments/20260906-qwen38/analyze_results.py`; first/last 10% training-loss window statistics in `experiments/20260909-drafter-adaptation/analyze_results.py`; paired-agreement refusal (`NOT_PAIRED`) when a completion hash differs |
| `PublishedDataTests` | 4 | `experiments/20260906-qwen38/evidence/request-examples.json` covers `humaneval_plus` and `math_500` and matches every recorded `request_sha256`; both `eval_prompts_en200.jsonl` and `eval_prompts_zh200.jsonl` contain 200 valid non-empty JSONL prompts whose file SHA-256 matches `split_manifest_{en,zh}.json`; both published `data/summary.json` files match fresh offline recomputation |
| `ReadmeEvidenceParityTests` | 4 | every headline metric in the 4 numbered results of `README.md` and `README_CN.md` (MTP7 and DFlash 2-7 throughput, speedups and TPOT; concurrency-4 seed-20260908 counterexample wall times and normal-correct ratios `0.8713` and `0.9635`; Setting A and B agreement, joint-prefix acceptance and vLLM c1 throughput; Round 5 repeat gains, Round 6 five-block means/minimum `+2.1%` and `20`–`24` byte-identical counts) matches recomputed values from saved data |
| `ReportGateIntegrationTests` | 2 | `experiments/20260906-qwen38/validate_report.py` returns 8 `PASS` rules (`REPORT_GATE=PASS`); `experiments/20260909-drafter-adaptation/validate_report.py` returns 9 `PASS` rules (`ADAPTATION_GATE=PASS`) |

## Independent summary reaggregation

To reaggregate `experiments/20260906-qwen38/data/summary.json` into a separate folder without touching published files:

```bash
python experiments/20260906-qwen38/analyze_results.py \
  --groups experiments/20260906-qwen38/data/groups.json \
  --output experiments/20260906-qwen38/regenerated
```

Compare `experiments/20260906-qwen38/regenerated/summary.json` with `experiments/20260906-qwen38/data/summary.json`.

## What is not tested offline

- Starting vLLM 0.28.0 on an H100 NVL, loading `Qwen/Qwen3.8-27B` or `incoai/Qwen3.8-27B-DFlash2`, or streaming live requests (the 2026-09-15 verbatim replay is recorded in `experiments/20260906-qwen38/evidence/readme-replay-20260915/`).
- Re-running EvalPlus or Math-Verify graders on raw model completions (saved grades are reconciled, not re-executed).
- GPU fine-tuning of the target LoRA or continued training of the draft model and selector (`train_drafter.py` requires an H100 NVL class GPU; peak allocation reached about 86 GiB on a 95,830 MiB card).
- Regenerating PNG figures with `tools/make_readme_figures.py`, which requires Matplotlib (`experiments/20260906-qwen38/requirements-figures.txt`) and an installed CJK font.
