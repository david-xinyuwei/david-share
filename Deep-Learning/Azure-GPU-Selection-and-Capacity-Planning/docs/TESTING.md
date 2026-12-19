# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what the offline checks in this topic folder verify and what they do not verify.

## Checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Hub offline tests | `python -m unittest discover -s tests -v` | Python 3.8+ (standard library only) | All five chapter folders and bilingual READMEs exist, headline numbers in the hub README match each chapter's source file, and every Python script in the five chapters parses cleanly | Live Azure GPU benchmark performance or Azure App Service deployment |
| Chapter 2 evidence validator and unit tests | `cd OSS-Model-Capacity-Planning-on-NVIDIA-GPUs && python tools/validate_evidence.py && python -m unittest discover -s tests -v` | Python 3.8+ and Git LFS objects pulled | SHA-256 hashes, Top-N CSV arithmetic, README link resolution and public-boundary checks for all three AIConfigurator runs | Accuracy of AIConfigurator models vs live serving |
| Chapter 4 offline tests | `cd Isaac-Sim-Real-Time-Simulation-on-NCv6 && python -m unittest discover -s tests -v` | Python 3.9+ (standard library only) | `frame_budget.py` reproduces the chapter's frame budget, real-time factors and sensor load for the 40 ms example, and counts per-second FPS from a list of frame times with the recorder's Mean FPS formula (8 tests) | Any Isaac Sim frame rate on Azure; Isaac Sim was not run |
| Chapter 5 offline tests | `cd Driving-Model-Training-Memory-Bandwidth-and-DDP && python -m unittest discover -s tests -v` | Python 3.9+ (standard library only) | The saved outputs of the six CPU programs match the chapter's pages, the DDP average and the tensor-parallel sum follow from them, every derived number follows from the quoted sources and the runs, and every quotation on the pages is in `evidence/sources.json` (16 tests) | Any GPU speed or memory use; no GPU was used |

Measured on 2026-12-09 on a Windows VM with Python 3.13: 3 runs of the Chapter 2 unit tests (`python -m unittest discover -s tests`, 10 tests, OK) took 4.95 s to 5.32 s.

## Hub offline tests

```bash
python -m unittest discover -s tests -v
```

| Test class | Tests | What it asserts |
|---|---|---|
| `ChapterStructureTests` | 2 | All five chapter folders with EN/CN READMEs and hub docs (`README.md`, `README_CN.md`, `docs/TESTING.md`, `docs/TESTING_CN.md`) are present |
| `EvidenceParityTests` | 5 | Every decisive number and entrypoint cited in the hub README (`9,860` → `16,309` tok/s, `+65.4%`, `1,777` → `2,235` tok/s, `+25.8%`, `4.75x`, AIConfigurator `0.11.0`, `src/cli_estimator.py`, Chapter 4's `33.3 ms`, `37.30 FPS` and `frame_budget.py`, Chapter 5's `100,064,714`, `1.6 GB`, `295` and `roofline.py`) appears verbatim in its source chapter |
| `ChapterPythonSyntaxTests` | 1 | Every `.py` file across the hub and chapters parses with `ast.parse` without syntax errors |

## What is not tested offline

- Live Azure NC/ND GPU VM benchmarks (Chapter 1) require provisioning the target SKU and running vLLM.
- Running NVIDIA AIConfigurator `0.11.0` from scratch (Chapter 2) requires installing `OSS-Model-Capacity-Planning-on-NVIDIA-GPUs/requirements-repro.txt`.
- Launching the Streamlit web interface or deploying to Azure App Service (Chapter 3) requires `streamlit` and Azure credentials.
- Running NVIDIA's Isaac Sim Nova Carter benchmark (Chapter 4, Step 4) requires an NCv6 VM with Isaac Sim installed; it was not run.
- Timing or profiling a training step on A100, H100 or H200 (Chapter 5) requires those GPUs; it was not done.
