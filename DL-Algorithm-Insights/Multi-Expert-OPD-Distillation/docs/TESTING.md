# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page says what each check in this project proves, what the offline tests assert, how the GPU scripts relate to the reported numbers, and what is not tested locally.

## The checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | file and bilingual documentation integrity, valid syntax and pinned hyperparameters of every training/eval script, GSM8K answer extraction and Wilson 95% CI formulas, OPD/GKD mathematical identities, Git LFS pointer or JSON validity for `data/*.json`, `--help` execution of all CLI scripts under `scripts/`, and number parity across `README.md`, `README-CN.md`, `docs/EXPLANATION.md`, `docs/EXPLANATION_CN.md`, and `gbb_share_opd_*.html` | that HuggingFace downloads, CUDA kernels, or H100 training runs succeed |
| Diagram and chart regeneration | `python scripts/generate_diagrams.py --output-dir images` and `python scripts/generate_loss_curve.py --output-dir images` | `Pillow`, `matplotlib` | the three PNG figures under `images/` regenerate from the recorded Run 1 to Run 6 numbers and diagrams | any end-task accuracy beyond the logged numbers |
| Single-GPU GSM8K OPD loop | `python scripts/run_opd.py` and `python scripts/eval_opd.py --checkpoint <dir> --n 100` | 1 x H100 NVL (36 GB+ VRAM), `requirements.txt`, HuggingFace access | reproduces the early Phase 1-2 GSM8K same-family path (`DeepSeek-R1-Distill-Qwen-1.5B` <- `hbx/JustRL-DeepSeek-1.5B`) | cross-domain HumanEval gains |
| Cross-domain Run 11 DDP training | `OUTPUT_DIR=./outputs/run11 accelerate launch --num_processes 2 --mixed_precision bf16 data/run11_train_script.py` | 2 x H100 NVL (`Standard_NC80adis_H100_v5`), ~6 hours, ~$90 Azure compute | reproduces Run 11 (`Qwen2.5-Math-1.5B-Instruct` <- `Qwen2.5-Coder-7B-Instruct`, 738 steps, 2 epochs) | Phase 6 Run 12 continuation or v3 multiprocessing evaluation (scripts not published separately) |
| Plain SFT v2 control training | `OUTPUT_DIR=./outputs/sft_v2 python data/sft_v2_train_script.py` | 1 x H100 NVL, ~13 minutes | reproduces the Phase 7 standard-LR SFT control (`lr=2e-5`, MBPP + 2,500 CodeAlpaca subsample) | a matched offline-distillation ablation with identical sample count and batch size |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 24 tests make no network, GPU, or Azure calls and require no third-party ML packages. Measured on 2026-12-09 on a Windows VM with Python 3.13: 3 runs of the command above took 0.46 s to 0.52 s from start to exit, and unittest reported 0.34 s to 0.38 s.

| Test class | Tests | What it asserts |
|---|---|---|
| `RepositoryStructure` | 4 | every required file exists and is non-empty; every `docs/*.md` page has its language twin and links back to the root README; all three PNG figures have valid PNG headers and dimensions; all six `data/*.json` files are either valid Git LFS v1 pointers (with a 64-hex SHA-256 `oid` and positive `size`) or valid JSON |
| `ScriptSyntaxAndConfiguration` | 5 | every Python script under `scripts/`, `data/`, and `tests/` parses cleanly with `ast.parse`; `scripts/run_opd.py` imports lazily and keeps its documented defaults and helper behavior; `data/run11_train_script.py` pins `Qwen2.5-Math-1.5B-Instruct`, `Qwen2.5-Coder-7B-Instruct`, `STUDENT_VOCAB=151936`, `lmbda=1.0`, `beta=1.0`, `learning_rate=5e-7`, `lm_head.float()`, and `generation_kwargs`; `data/sft_v2_train_script.py` pins `learning_rate=2e-5`, cosine scheduler, and `warmup_ratio=0.03`; `scripts/generate_loss_curve.py` holds the exact Run 1-6 losses and GSM8K accuracies (`19.0%`, `18.0%`, `0.0%`) |
| `AnswerExtractorAndWilsonCI` | 6 | `scripts/eval_opd.py` `extract_answer` handles `#### 460`, trailing punctuation (`460.`), thousands commas, `.0` integers, negatives, and fallback; `wilson_ci` handles `n=0` and bounds; `wilson_ci` reproduces every published percentage and 95% Wilson CI for Run 7e GSM8K, Run 9 HumanEval, Run 11 HumanEval (greedy and pass@10), and all Phase 6-7 v3 evaluator counts and deltas |
| `OpdMathFormulas` | 5 | reverse KL satisfies Gibbs' inequality and asymmetry; GKD loss interpolates forward KL (`beta=0`) and reverse KL (`beta=1`); multi-teacher weighted KL matches DeepSeek-V4 Eq. (29); the SFT cross-entropy (`-ln(0.70) = 0.36`) and reverse-KL (`0.1365` exact) worked example reproduces; full-vocab logit storage (`100,000` vocab x 4 bytes = `400 KB/token`, 10 teachers x 32K = `128 GB/sample`) matches |
| `EvidenceParity` | 4 | all headline numbers from the five results match across `README.md`, `README-CN.md`, `docs/EXPLANATION.md`, and `docs/EXPLANATION_CN.md`; `gbb_share_opd_en.html` and `gbb_share_opd_cn.html` match Run 11 and SFT v2 numbers; all relative links in `README.md` and `README-CN.md` resolve on disk; all four scripts under `scripts/` exit 0 on `--help` without a GPU |

## What is not tested locally

- **GPU execution and model weights.** Training (`run_opd.py`, `run11_train_script.py`, `sft_v2_train_script.py`) and model inference (`eval_opd.py`) require CUDA GPUs, PyTorch, TRL, and HuggingFace downloads; they are not run by `unittest`.
- **Git LFS JSON payloads when pointers are not pulled.** The six files under `data/*.json` are stored via Git LFS. In a pointer-only checkout, `tests/test_offline.py` verifies pointer syntax and relies on `docs/EXPLANATION.md`, `scripts/generate_loss_curve.py`, and `gbb_share_opd_*.html` for metric parity; if you run `git lfs pull`, the same test parses each hydrated JSON file directly.
- **Unpublished Phase 6 artifacts.** `data/run11_training.log`, `data/run11_eval_pass10.log`, the Run 12 continuation log, and the v3 `multiprocessing` evaluator script are summarized in [docs/EXPLANATION.md](EXPLANATION.md) but are not stored as standalone files in this repository.
