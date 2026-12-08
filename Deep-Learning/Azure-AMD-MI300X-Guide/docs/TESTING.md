# Testing

[中文](TESTING_CN.md) · back to the [README](../readme.md) · [中文 README](../README-CN.md)

This page states what each offline check in this topic folder proves, which commands run it, what each test class asserts, and what is not tested without live Azure MI300X GPUs.

## The three offline checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Topic-hub offline tests | `python -m unittest discover -s tests -v` | Python 3.10+ standard library only | Hub README pair structure (`readme.md` and `README-CN.md`), four-question to four-result alignment, presence of the three merged chapters and `docs/` twins, evidence parity for every decisive number reported in the hub Results section against `docs/GUIDE.md` and chapter raw data, preservation of key guide commands, and resolution of relative links and cited chapter scripts | Live Azure ND MI300X v5 deployment, current container availability, or GPU throughput |
| Chapter 2 offline suite (MiMo-V2.5-Pro optimization & RCCL) | `cd LLM-Inference-Optimization-on-Azure-GPU-VMs && python -m unittest discover -s tests -v && python tools/build_evidence.py --check && python tools/build_readme.py --check && python tools/draw_diagrams.py --check && python tools/check_repo.py && python tools/render_launch.py --list` | Python 3.10+ (Linux/macOS adds 5 shell-syntax tests; Windows skips those 5) | Raw log projection parsing, evidence manifest SHA-256 integrity, measurement recomputation, launch-profile rendering and ablation switches, diagram ledger hashes, bilingual parity, and public-content redaction inside Chapter 2 | Live GPU serving, long-term stability, or repackaged container GPU execution |
| Chapter 3 offline suite (host-driver AllReduce regression) | `cd MI300X-ROCm-Host-Driver-AllReduce-Regression && python tools/verify_case.py --check && python -m unittest discover -s tests -v` | Python 3.10+ standard library only (Linux adds `bash -n scripts/*.sh` and `bash scripts/run_container.sh --help`) | Agreement of all 12 native runs, 264 phase measurements, 44 comparison rows, driver-isolation diagnostics, kernel boot symptom counts, SHA-256 manifest hashes, bilingual generated tables, and redaction guards inside Chapter 3 | Physical-host GIM/firmware state, driver-only rollback recovery, or live AllReduce bandwidth on another VM |

## Topic-hub offline tests

```bash
python -m unittest discover -s tests -v
```

The 15 tests call no cloud API, start no container, and require no GPU. They read the hub Markdown pages, the migrated guide under `docs/`, and the immutable JSON, CSV, and raw text evidence inside the three chapter folders.

| Test class | Tests | What it asserts |
|---|---|---|
| `TopicStructureTests` | 4 | `readme.md`, `README-CN.md`, `docs/GUIDE.md`, `docs/GUIDE_CN.md`, `docs/TESTING.md`, and `docs/TESTING_CN.md` exist with their expected filenames and back-links; all three merged chapters have bilingual READMEs; required chapter evidence files and the sibling `Large-MoE-Precision-and-Deployment-Guide` folder exist; both hub READMEs have 4 numbered questions matching 4 numbered, anchor-linked results |
| `GuideEvidenceParityTests` | 3 | Every decisive benchmark number in Result 1 (`2771.4`, `2031.1`, `2351.2`, `1652.3`, `3554.4601`, `5428.2653`, `1.4027`, `6.52`) appears verbatim in both `docs/GUIDE.md` / `docs/GUIDE_CN.md` and the hub README pair; key deployment and benchmark commands are preserved in the migrated guide; Result 2 comparison figures (`-24%`, `-39%`, `480.9`, `316.8`, `52%`, `4,574`, `4,176`, `10%`, `1,536`, `1,128`, `36%`) match Chapter 1 |
| `OptimizationEvidenceParityTests` | 3 | Result 3's 64K A/B numbers (`743` -> `934`, `+25.65%`) recompute directly from the raw samples in `ab-64k-bs16.json` and match `measurements.json`; tuned fused-MoE stage gains (`16,716` -> `20,781`, `+24.32%`; `2,209` -> `2,487`, `+12.56%`) match `measurements.json`; two-node RCCL averages and 16 GiB values (`354.57`, `361.31`, `359.24`, `364.28`) match the raw `all_reduce_perf` logs |
| `HostDriverRegressionParityTests` | 3 | Result 4's 1 GiB out-of-place native AllReduce numbers (`314.60` -> `41.78`, `86.72%`; `314.81` -> `41.74`, `86.74%`) and run counts (`12` runs, `264` measurements, `44` CSV rows, `all_data_validation_passed=True`) match `comparison.csv` and `native-summary.json`; loaded drivers (`6.12.12`, `6.16.13`) and container-control / isolation values (`321.67`, `37.44`) match `native-summary.json`; kernel boot symptom counts (`0/0/0` vs `4/4/8`) match `kernel-symptom-counts.json` |
| `HubLinksAndCommandsTests` | 2 | Every relative Markdown link and `<img>` path in `readme.md`, `README-CN.md`, and `docs/*.md` resolves to an existing file or folder; every chapter script cited in `Steps` / `操作步骤` exists on disk |

## Chapter CI workflows

Two GitHub Actions workflows validate the two code-bearing chapter folders on `ubuntu-latest` and `windows-latest` (Python 3.10 and 3.12):

- [`.github/workflows/llm-inference-optimization-ci.yml`](../../../.github/workflows/llm-inference-optimization-ci.yml) runs `compileall`, 110 unit tests (`5` skipped on Windows for Linux/macOS bash checks), evidence/README/diagram freshness checks, the public-content audit, and `render_launch.py --list` in `LLM-Inference-Optimization-on-Azure-GPU-VMs/`.
- [`.github/workflows/mi300x-host-driver-regression-ci.yml`](../../../.github/workflows/mi300x-host-driver-regression-ci.yml) runs `verify_case.py --check`, 17 unit tests, shell syntax checks, and idempotent regeneration checks in `MI300X-ROCm-Host-Driver-AllReduce-Regression/`.

## What is not tested offline

- Provisioning an Azure `Standard_ND96isr_MI300X_v5` VM, configuring 8-disk NVMe RAID0, or pulling external ROCm container images (`rocm/sgl-dev`, `rocm/vllm-dev`).
- Running live SGLang, vLLM, or EvalScope benchmarks on DeepSeek R1 671B, Qwen3-235B-A22B, Qwen 2.5 72B, Qwen 2.5 VL 7B, or MiMo-V2.5-Pro.
- Reproducing the AMDGPU `6.12.12` -> `6.16.13` kernel-driver upgrade, reboot, or a driver-only rollback on a live GPU node.
- Third-party figures summarized in `MI300X-vs-H200-Inference-Benchmark/` (verified against that chapter's Markdown only, not re-fetched from external websites).
