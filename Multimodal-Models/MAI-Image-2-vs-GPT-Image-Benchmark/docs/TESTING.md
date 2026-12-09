# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page documents every offline check wired into CI, what each of the 15 test classes in `tests/` asserts, how text rendering and invoice prices are scored, and what is not covered by offline checks.

## The seven CI checks

All seven commands run in `.github/workflows/mai-image-benchmark-ci.yml` with Python 3.13, the pinned packages in `requirements.txt` plus `pytest`, and Git LFS JSON/CSV/TXT data pulled. None calls an Azure endpoint or requires credentials. Measured on 2026-12-09 on a Windows VM with Python 3.13, 3 runs each: `python -m pytest tests -q` took 4.95 s to 5.11 s, `python scripts/render_paired_report.py --check` 1.82 s to 4.27 s, and the dry run `python scripts/benchmark_5way_v2.py --mai-model MAI-Image-2.6 --gpt-model gpt-image-2.5-flare:medium,high --dry-run` 0.32 s to 0.34 s.

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline test suite | `python -m pytest tests -q` | Python, `requirements.txt`, `pytest`, LFS JSON/CSV/TXT | 95 tests (1,230 subtests) covering runner request contracts, archive SHA-256 integrity, scoring rules, invoice math, public-boundary redaction, and rendered README layout | that Azure endpoints accept live calls or reproduce latencies |
| Rendered report parity | `python scripts/render_paired_report.py --check` | Python and LFS JSON/CSV | `README.md` and `README_CN.md` match byte-for-byte what the archived evidence in `data/` renders | aesthetic quality or human read-through |
| Invoice price derivation | `python scripts/effective_prices.py data/billing-20260920 --check` | Python and billing JSON | `effective-prices.json` equals `PreTaxCost` divided by billed tokens from the archived Azure Cost Management `ActualCost` response | future published list prices or negotiated discounts |
| Text rendering scores (easy set) | `python scripts/score_text_rendering.py --check data/text-rendering-20260918/text-scoring.json` | Python and text-scoring JSON | all 120 sample scores match the saved judge transcriptions under the whitespace-insensitive scoring rule | that the judge has zero error on distorted glyphs |
| Text rendering scores (hard set) | `python scripts/score_text_rendering.py --check data/text-hard-20260919/text-scoring.json` | Python and text-scoring JSON | all 382 sample scores match the saved judge transcriptions under the same rule | that Chinese is officially supported on MAI-Image-2.6 |
| Headwear-swap edit (GPT-Image-2) | `python scripts/summarize_edit_hat_swap.py data/edit-hat-swap-20260909-auto --check` | Python and edit archive JSON/images | 2 rounds, 8 outputs, reversed round-2 order, `size=auto` contract, SHA-256 match and 5-item checklist completeness | aesthetic preference |
| Headwear-swap edit (GPT-Image-2.5) | `python scripts/summarize_edit_hat_swap.py data/edit-hat-swap-gpt25-20260921 --check` | Python and edit archive JSON/images | 2 rounds, 6 outputs, reversed round-2 order, `size=auto` contract, SHA-256 match and 5-item checklist completeness | aesthetic preference |

## Offline test classes

```powershell
python -m pytest tests -q
```

All 95 tests call no live service. HTTP responses are mocked only inside unit tests (`test_runner.py`).

| Test file | Test class | Tests | What it asserts |
|---|---|---|---|
| `tests/test_edit_hat_swap.py` | `EditHatSwapEvidenceTests` | 8 | two rounds in reversed order; input JPEG SHA-256 and dimensions (553x311); 5-item checklist completeness; aspect-ratio flag computed from pixels; tampered output rejection; Test 12 rendering and superseded archive boundaries |
| `tests/test_layout_gates.py` | `LayoutGateTests` | 8 | every `#anchor` resolves to a heading; required Purpose/Results/Steps and sub-sections exist; architecture and measured topology are two separate Mermaid diagrams; pinned `requirements.txt` install; model-version coverage in Steps; retired paths/models absent; every delivered script and top-level entry is documented |
| `tests/test_paired_summary.py` | `PairedSummaryTests` | 1 | non-terminal run state (`WARMUP`) cannot produce a final report |
| `tests/test_paired_summary.py` | `CompleteMatrixTests` | 8 | 4 warmups excluded from the 88-sample matrix; failed sample stays in planned denominator; warmup usage matches response metadata; wrong provider rejected; non-finite duration rejected; round-2 order locked; source snapshot and public redaction projection hashes verified |
| `tests/test_public_artifacts.py` | `PublicArtifactTests` | 5 | non-billing archives omit financial fields (`price`, `cost`, `usd`); billing archive derives strictly from Azure Cost Management `ActualCost` meters; runner and archived source hold no financial constants; text-scoring archives carry the whitespace-insensitive rule; no local user paths or credential markers in archived Python files |
| `tests/test_report.py` | `ComparisonReportTests` | 11 | every configuration appears in both rounds; failed samples are never replaced by older images; missing or mismatched images rejected; dated headers mark cross-session cells; latency table renders failures; reproduction covers every archive; exceptions keep planned denominator; human-readable labels; idempotent generation removing retired models |
| `tests/test_report.py` | `TierCoverageClaimTests` | 6 | title claims "All Quality Tiers" only when every accepted tier of each measured GPT deployment is present; unknown models raise `ValueError`; MAI has no tiers |
| `tests/test_report.py` | `AutoTierAttributionTests` | 2 | `TOKENS_TO_TIER` inference does not exist; `auto` sorts last and requires explicit tiers in `OFFICIAL_TIERS` |
| `tests/test_run_edit_hat_swap.py` | `PublicEditRunnerTests` | 9 | round-2 order reversed and `size=auto` sent only to GPT; legacy GPT-Image-2 labels still verify; non-JPEG rejected; two-round output verification and tamper rejection; edit commands and anchors exposed in both READMEs; forced-square outputs never rendered |
| `tests/test_runner.py` | `RequestEvidenceTests` | 8 | all 6 GPT quality tiers preserve usage, 900 s timeout and SHA-256; `quality=auto` captures `service_quality`; MAI omits `quality`; `web_grounding` pair changes only that boolean and rejects string booleans; HTTP 429 retry wait recorded; invalid PNG dimensions rejected; API-key mode does not call Entra CLI |
| `tests/test_scoring_and_prices.py` | `ScoringRuleTests` | 8 | wrapped lines do not penalize spelling; whitespace excluded from denominator; character-level best-window matching and exact-segment substring matching; multi-line segments; `"NONE"` scores 0; archived text scores and judge calibrations reproduce and match study targets |
| `tests/test_scoring_and_prices.py` | `InvoiceDerivationTests` | 4 | archived billing prices reproduce from raw Cost Management JSON; floating-point rates round to cents; per-1,000-image cost uses measured token constants; zero-usage and unknown meters ignored |
| `tests/test_section_readability.py` | `SectionReadabilityTests` | 11 | grounding and edit sections quote verbatim frozen prompts; project inputs and results are never collapsed in `<details>`; capabilities and no-quality-score boundary precede image comparisons; images precede metrics and grounding; text sections render scored images; inputs precede first tables; preservation and alpha-channel boundaries stated; human-readable labels and input SHA-256 present |
| `tests/test_summary.py` | `SummaryTests` | 3 | descriptive mean, P50, linear-interpolated P95 and sample stddev; non-terminal state rejected; non-MAI model rejected in MAI-only summarizer |
| `tests/test_web_grounding.py` | `GroundingPublicationTests` | 3 | provenance hashes and complete 12-sample record match; 8 selected images rendered inline in main READMEs without satellite pages; selected 4-vs-4 metrics match raw samples (`4/4` vs `1/4`, `0` vs `3` HTTP 408) |

## Scoring and measurement rules

- **Request latency vs logical duration**: request latency spans `requests.post` through receipt of the full HTTP response for successful image-producing attempts only (excluding JSON/base64 decoding, disk write and `pacing_wait_seconds`). Logical duration spans retries, backoff waits and response processing across all planned samples.
- **Text rendering scoring**: each generated image is transcribed by `gpt-5.6-terra` and compared against target segments with all whitespace stripped. Character accuracy uses the best-matching equal-length window; exact segments require the whole target as a verbatim substring. Judge calibration renders the exact study targets with Microsoft YaHei (`msyh.ttc`) and scores them with the same rule.
- **Invoice cost per 1,000 images**: effective rate = `PreTaxCost / UsageQuantity` from Azure Cost Management `ActualCost` (`data/billing-20260920/cost-query-response.json`), multiplied by each configuration's constant measured output-image tokens per 1024x1024 image.

## What is not tested offline

- Live Azure deployments, quota availability, regional latency reproducibility, and Microsoft Entra or API-key authentication against live endpoints.
- Visual aesthetics, subjective image quality ranking, or blind human evaluation (images are shown side by side for reader judgement).
- Resolutions other than 1024x1024 for text-to-image (except the merged `GPT-Image-2-Token-Bucket-Benchmark/` chapter, which tests 1024x1536 and 1536x1024), multi-image references, or concurrency above 1.
- The two merged sub-folders (`Image-Generation-US-Region-Benchmark/` and `GPT-Image-2-Token-Bucket-Benchmark/`) keep their own archived files and are not modified by `scripts/render_paired_report.py`.
