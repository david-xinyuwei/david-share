# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what the offline checks in this folder verify, how to run them, what each test class asserts, and what is not tested offline.

## What is checked

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | all 9 chapter folders and bilingual READMEs exist; every quantitative figure quoted in the hub README appears in its source chapter README; the Chapter 8 WARC document funnel is strictly decreasing and `5728 - 180 == 5548`; `after.jsonl` holds 4 valid JSONL records totaling 40,103 characters and 10,228 tokens; `warc.paths.gz` is a valid gzip archive or Git LFS pointer; all 3 notebooks are valid JSON; all 4 chapter `.py` scripts parse with `ast` and define their documented functions and stages | that GPU kernels, cloud training jobs, Docker containers, or Azure services succeed at runtime |
| Chapter 1 diagram generator (manual) | `python generate_diagrams.py` (inside `Distributed-Training-Parallelism-Guide`) | Python + `Pillow` | regenerates the 4 PNG figures in `Distributed-Training-Parallelism-Guide/images/` | distributed GPU scaling or NCCL throughput |
| Chapter 8 WARC pipeline (manual) | `python3 process_common_crawl_dump.py CC-MAIN-2023-23` and `python minhash_deduplication.py` | Linux environment with `datatrove`, `nltk`, `warcio`, `trafilatura` and a downloaded Common Crawl WARC shard | runs the 6-stage filtering pipeline and 4-stage MinHash deduplication locally | cluster-scale throughput across a full Common Crawl crawl |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 18 tests use only the Python standard library and make no GPU, Azure, or network calls.

| Test class | Tests | What it asserts |
|---|---|---|
| `ChapterStructureTests` | 3 | all 9 chapter folders exist with their exact-case English and Chinese README filenames and non-empty bodies; `README.md`, `README_CN.md`, `docs/TESTING.md`, and `docs/TESTING_CN.md` exist; both hub READMEs link all 9 chapter folders |
| `EvidenceParityTests` | 9 | one test per chapter checks that the numbers, dates, model/VM names, and metrics cited in both hub READMEs appear verbatim in the source chapter README; Chapter 4 recomputes the 30-item optimizer list from `Optimizers/readme.md`; Chapter 8 checks the monotonic document funnel and `5728 - 180 == 5548` |
| `WarcDataAndNotebooksTests` | 3 | `Make-High-Quality-Dataset-From-WARC/after.jsonl` has 4 valid JSONL rows from `CC-MAIN-2023-23` (`language == "en"`) whose character count (`40103`) and token sum (`10228`) match the chapter log; `warc.paths.gz` is either a valid Git LFS pointer or a readable gzip file naming `CC-MAIN-2023-23`; all 3 `.ipynb` notebooks parse as JSON with non-empty `cells` |
| `ChapterScriptsSyntaxTests` | 3 | all 4 chapter `.py` files (`generate_diagrams.py`, `download_warc_file.py`, `process_common_crawl_dump.py`, `minhash_deduplication.py`) parse with `ast.parse`; `generate_diagrams.py` defines its 4 diagram functions and their 4 PNG outputs exist; the WARC scripts reference all documented DataTrove pipeline stages and CLI error checks |

## What is not tested offline

- Multi-GPU and multi-node training runs in Chapters 1, 2, 3, 4, 5, 6, and 7 (NCCL, DeepEP/NVSHMEM, MS-AMP/MSCCL compilation, BitsAndBytes paged optimizers, FlashAttention 2 padding-free SFT, Unsloth CPT, Megatron-DeepSpeed, and Nanotron).
- Live Common Crawl WARC downloads, DataTrove execution, and Azure OpenAI synthetic Q&A notebooks in Chapter 8 (`corpus-suggestions.ipynb`, `generate-QA.ipynb`, `数据清洗步骤-dataclean.ipynb`).
- Azure CycleCloud Workspace for Slurm deployment, `azslurm` autoscaling, and ND-series InfiniBand jobs described in Chapter 9.
