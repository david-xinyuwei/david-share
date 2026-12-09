# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page records what the offline checks in this repository verify, how to run them, what each test class asserts, and what requires live Azure GPU hardware.

## Checks at a glance

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python standard library only | all 9 merged chapter folders and READMEs exist; all 17+ `.py` files parse cleanly and `OAI-OSS-on-Azure/fine-tune-transfomers.ipynb` is valid JSON; `fair_benchmark.py` paging constants and pure helper functions work; LFS pointers or JSON/CSV artifacts are well-formed; every number in the README Results list traces back to the chapter and docs files and derived ratios match the raw 3-run JSON | GPU kernel speed, vLLM/SGLang runtime compatibility, or live Azure VM behavior |
| Eager & CUDAGraph attention benchmarks | `python scripts/benchmark_vllm.py`, `scripts/benchmark_batch_sweep.py`, `scripts/benchmark_advanced.py`, `scripts/robust_test.py` | NVIDIA GPU (A100, H100, or RTX Pro 6000) + `vllm`, `flashinfer`, `flash-attn` | live throughput differences between `FLASHINFER` and `FLASH_ATTN` on the target GPU and software stack | behavior on other model sizes or newer engine releases |
| H100 Qwen3-32B-FP8 benchmark | `python3 scripts/bench_0112.py --url http://localhost:8088 --model /models/Qwen3-32B-FP8` | Azure NC40ads_H100_v5 + Docker `vllm/vllm-openai:v0.11.2` + `Qwen/Qwen3-32B-FP8` | live QPS, TTFT, and throughput from concurrency 1 to 512 against a running vLLM server | multi-node or BF16/long-context behavior |
| Chapter validations (PD disaggregation, Qwen3-235B, Qwen-Reranker, OAI-OSS, Fara-7B) | commands inside each chapter folder | 1× to 4× Azure H100 NVL VMs (or A10/CPU for `OAI-OSS-on-Azure`) | live behavior of each chapter's engine, model, and serving stack | cross-node RDMA scaling (not tested in `Disaggregated-LLM-Inference/`) |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 19 tests run with no GPU, no network, no Azure access, and no third-party packages. Measured on 2026-12-09 on a Windows VM with Python 3.13: 3 runs of the command above took 0.24 s to 0.26 s from start to exit, and unittest reported 0.12 s to 0.13 s.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestRepositoryLayout` | 4 | root `README.md` / `README-CN.md` and all 4 `docs/` pages exist and are non-empty; all 9 merged chapter folders and their READMEs (including the nested `Qwen3.5-122B-Azure-vs-AWS-Benchmark/`) exist; both root READMEs link every chapter folder and both docs pairs; every `docs/` page links back to the README |
| `TestPythonSyntaxAndStructure` | 3 | every `.py` file under the project (root and all chapters, at least 17 files) parses cleanly with `ast.parse`; `fair_benchmark.py` defines its documented constants (`BATCH_SIZE=32`, `SEQ_LEN=512`, `NUM_HEADS=32`, `NUM_KV_HEADS=8`, `HEAD_DIM=128`, `PAGE_SIZE=256`, 2 pages per sequence, 64 total pages, 4:1 GQA ratio) and 5 benchmark functions without importing `torch`; `OAI-OSS-on-Azure/fine-tune-transfomers.ipynb` is valid JSON with 52 cells configuring `openai/gpt-oss-20b` and `Mxfp4Config(dequantize=True)` |
| `TestPureScriptHelpers` | 3 | `generate_prompt` extracted via AST from `scripts/bench_0112.py` and `scripts/full_bench.py` returns exact `4 * tokens` character lengths for 0, 128, 1,024, and 10,240 tokens; `scripts/benchmark_batch_sweep.py` imports cleanly with standard-library dependencies only, keeps `BATCH_SIZES=[1, 2, 4, 8, 16, 32, 64, 128]` and `RUNS_PER_CONFIG=3`, and `print_summary` flags winner crossovers; `scripts/benchmark_advanced.py` and `scripts/robust_test.py` contain their documented test configurations |
| `TestResultsArtifacts` | 3 | all 7 files under `results/` (`a100_*.json`, `h100_results.json`, `rtx6000_*.json`) are either valid Git LFS pointers (with `sha256` OID and positive size) or valid JSON objects; `Qwen-Reranker/h100_reranker_test_results_20250922_063411.csv` is a valid Git LFS pointer or valid CSV with expected columns; `requirements.txt` lists `vllm`, `torch`, `flashinfer`, and `flash-attn` |
| `TestEvidenceNumberParity` | 4 | the 3-run raw JSON embedded in `docs/EXPLANATION.md` recomputes the reported RTX Pro 6000 means (`2,644` / `2,620`, `2,290` / `2,096`, `8,723` / `9,100`) and margins (`+0.9%`, `+9.3%`, `-4.1%`); key derived ratios (A100 `2.65x`/`2.44x`/`+15.4%`, H100 FA2 `+7.5%`/`-40%` TTFT, PD `-52%`/`-85%` P99 ITL) match arithmetic; every non-single-digit number in `README.md`'s numbered Results list appears in `docs/EXPLANATION.md` or the chapter files; headline metrics of each chapter are present verbatim in that chapter's own README |
| `TestBilingualAndLinkIntegrity` | 2 | both `README.md` and `README-CN.md` have matching counts of numbered questions and numbered results; every relative link and `<img>` path in both root READMEs resolves to an existing file or folder on disk |

## What is not tested offline

- **GPU execution and kernel timings**: `fair_benchmark.py`, `scripts/*.py`, and the chapter server/client scripts require NVIDIA GPUs (`A100`, `H100 NVL`, or `RTX PRO 6000 Blackwell`) with CUDA and installed inference engines (`vllm`, `flashinfer`, `flash-attn`, `sglang`, `ai-dynamo`, `nixl`).
- **Git LFS payload contents when LFS is not pulled**: `results/*.json` and `Qwen-Reranker/h100_reranker_test_results_20250922_063411.csv` may be stored as Git LFS pointers in a sparse checkout. Offline tests validate pointer syntax when pointers are present and parse JSON/CSV payloads once pulled.
- **External URLs and live Azure resources**: documentation hyperlinks, Docker Hub / Hugging Face downloads, Kubernetes PD deployment, and multi-node RDMA networking are not exercised by `tests/test_offline.py`.
