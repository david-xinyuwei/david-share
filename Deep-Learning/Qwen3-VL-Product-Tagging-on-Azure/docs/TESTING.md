# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in this repository proves, how the offline unit tests work, and what requires a live GPU or Azure OpenAI endpoint.

## The four checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python standard library only | all 13 Python scripts parse cleanly; all 9 training YAML configs carry required keys; all 35 JSON files are valid JSON or valid Git LFS pointers; pure JSON extraction, F1 scoring, base64 encoding, and latency summarization helpers pass; every number in the README Results summary exists in `docs/RESULTS.md`; referenced images exist | that vLLM, LLaMA-Factory, or Azure OpenAI accept requests |
| Public-repo asset validation | `python scripts/validate_public_repo.py` | `pillow`, `jsonschema`, and materialized Git LFS JSON (`git lfs pull`) | no sensitive markers appear in tracked text files; README links resolve; rendered Markdown images are at least 800 x 500 px; `data/sample_products.jsonl` conforms to `schemas/product_tag.schema.json` | serving speed or model accuracy |
| Q0 image-observed smoke test | `python scripts/smoke_openai_vlm.py --base-url http://localhost:8000/v1 --model Qwen/Qwen3-VL-8B-Instruct --image data/sample_images/synthetic_jacket.png` | running OpenAI-compatible VLM endpoint, `httpx`, `jsonschema`, materialized schema JSON | HTTP 200 response parses as valid JSON against `product_tag.schema.json` and mentions visible garment terms (`jacket`, `navy`, `collar`, `sleeve`, `formal`, or `solid`) | field-level accuracy on real retail catalogs |
| Quality, serving, and cross-model benchmarks | `scripts/batch_infer_openai_compatible.py`, `scripts/evaluate_predictions_v2.py`, `scripts/run_openai_vlm_bench.py`, `scripts/benchmark_concurrency.py`, `scripts/bench_gpt_vs_qwen.py` | 1x H100-class GPU (vLLM/SGLang) and/or Azure OpenAI Responses API endpoint plus Fashionpedia validation images | category accuracy, detail-tag F1, co-garment F1, P50/P95 latency, and request throughput on the tested validation split | generalization to a customer's private taxonomy without rerunning on that taxonomy |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 16 tests call no network, GPU, or Azure service and import only the Python standard library.

| Test class | Tests | What it asserts |
|---|---|---|
| `ScriptsSyntaxAndCli` | 3 | all 13 `.py` scripts under `scripts/` parse cleanly with `ast.parse` and define top-level functions; shell scripts carry shebang headers; no sensitive markers appear across text files |
| `ConfigsAndSchemas` | 4 | all 9 YAML training configs carry required SFT keys and controlled runs freeze vision tower and projector with `max_samples: 200`; all 35 `.json` artifacts under `schemas/`, `configs/`, and `data/` parse as valid JSON or conform to the 3-line Git LFS pointer format; `data/sample_products.jsonl` has 1 record whose image exists and expected tags carry valid fields; `data/gpt-vs-qwen/*.examples10.jsonl` contain 7, 8, and 10 rows of parseable tagging JSON |
| `EvaluationAndParsingHelpers` | 6 | `evaluate_tagging.parse_prediction`, `normalize_list`, and `prf` handle raw JSON, fenced JSON, prose-wrapped JSON, and empty sets; `evaluate_predictions_v2.extract_json` and `prf` match the v2 edge-case contract; `q0_openai_vlm_smoke.image_to_data_url` encodes `synthetic_jacket.png` losslessly; `run_openai_vlm_bench.percentile` and `summarize` compute latency percentiles and throughput while counting failed requests; `evaluate_predictions_v2.extract_json` parses all 25 rows across `data/gpt-vs-qwen/*.examples10.jsonl` |
| `EvidenceParityAndAssets` | 3 | every number in the 5-item `README.md` Results summary appears in `docs/RESULTS.md`; both root READMEs and both `docs/` pairs exist and Chinese docs link back to `../README-CN.md` and `../README.md`; every `images/` file referenced by `README.md` and `README-CN.md` exists and has a valid PNG or JPEG header |

## What is not tested offline

- **Git LFS JSON payload inspection when pointers are not pulled**: in a checkout without `git lfs pull`, the 35 `.json` artifacts are 128–131 byte pointer files. `ConfigsAndSchemas` verifies pointer integrity in that state and switches to full JSON parsing once `git lfs pull` materializes the bytes.
- **Live vLLM, SGLang, LLaMA-Factory, and Azure OpenAI calls**: GPU serving throughput, CUDA Graph compilation, QLoRA/Full LoRA/Full SFT training convergence, and Azure OpenAI Responses API latency require the hardware and endpoints listed in the [README](../README.md#steps).
- **Customer-private taxonomy quality**: all measured quality numbers in [docs/RESULTS.md](RESULTS.md) come from the 50-image public Fashionpedia validation split and must be repeated on the customer's own catalog before production sign-off.
