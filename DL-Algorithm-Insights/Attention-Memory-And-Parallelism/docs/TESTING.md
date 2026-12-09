# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in this folder proves, what each offline test class asserts, how the chapter scripts run, and what is not tested.

## The four checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | all root pages, docs pages, 3 chapter folders, 4 chapter scripts, key figures, and result artifacts exist; every chapter `.py` file parses with `ast.parse` and retains its documented constants; the worked formulas (KV capacity, SHUFFLE 5D addressing, MiMo-V2.5-Pro asymmetric padding and TP8 scale blocks, TP/EP teaching model, CSA/HCA compression) reproduce the numbers cited in the articles; every number in the root README Results list appears in its source doc or chapter | that GPU benchmarks match on new drivers or hardware |
| 5D figure redraw | `python scripts/make_figures.py` (inside `KV-Cache-5D-Layout/`) | `matplotlib>=3.7` | the 5 diagrams in `KV-Cache-5D-Layout/images/` regenerate cleanly from `T=4, D=4, X=2` | SGLang runtime kernel selection on ROCm |
| CSA + HCA standalone benchmark | `python3 -u scripts/standalone_csa_benchmark.py --output data/csa_benchmark_results.json` (inside `Long-Context-Efficient-Attention/`) | CUDA GPU (tested on H100 NVL 95 GB), `torch==2.7.0`, `pillow>=10.4.0` | algorithm-level compression ratio and forward latency scaling for naive PyTorch CSA (`m=4`, `top-k=64`) and HCA (`m'=64`) against `F.scaled_dot_product_attention` at `1K` to `128K` tokens | end-to-end DeepSeek-V4 accuracy, sliding-window or overlapped-compressor overhead |
| Gated DeltaNet kernel benchmark | `python3 scripts/gdn_kernel_benchmark.py --output results/benchmark_results.json` (inside `Gated-DeltaNet-Linear-Attention/`) | CUDA GPU (tested on H100 NVL 95 GB), `torch`, `flash-attn`, `fla`, `triton` | forward latency and peak GPU memory of `flash_attn_func`, `chunk_gated_delta_rule`, and `fused_recurrent_gated_delta_rule` at `1,024` to `131,072` tokens | end-to-end Qwen3.5 serving throughput or retrieval quality |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 20 tests require no GPU, no network access, and no third-party Python package. Measured on 2026-12-09 on a Windows VM with Python 3.13: 3 runs of the command above took 0.17 s to 0.21 s from start to exit, and unittest reported 0.048 s to 0.051 s.

| Test class | Tests | What it asserts |
|---|---:|---|
| `ChapterStructureTests` | 5 | root `README.md` / `README-CN.md`, `docs/EXPLANATION*.md`, `docs/TESTING*.md`, all 3 chapter folders (`KV-Cache-5D-Layout`, `Long-Context-Efficient-Attention`, `Gated-DeltaNet-Linear-Attention`) with their READMEs and `requirements.txt`, all 4 chapter `.py` scripts, 13 key overview and chapter figures, and both benchmark JSON/LFS artifacts exist and are valid |
| `ChapterScriptAstTests` | 4 | all 4 chapter Python files pass `ast.parse`; `make_figures.py` defines `T, D, X = 4, 4, 2` and all 5 figure functions; `standalone_csa_benchmark.py` defines `StandardAttention`, `CompressedSparseAttention`, and `HeavilyCompressedAttention` with defaults `dim=512`, `n_heads=8`, `compress_ratio=4/64`, `topk=64`; `gdn_kernel_benchmark.py` defines `SEQ_LENS` (`1024` to `131072`), `NUM_HEADS=16`, `HEAD_DIM=128`, `BATCH_SIZE=1`, `WARMUP_ITERS=5`, `BENCH_ITERS=20`, and the 3 benchmark functions |
| `WorkedFormulaTests` | 6 | 32-layer 128K-token 8-KV-head `head_dim=128` KV cache equals `16 GiB` (BF16) and `8 GiB` (FP8); SHUFFLE 5D `X = 16 / bytes` gives `16` (FP8) and `8` (BF16), yielding K `[B, H, 12, 64, 16]` and V `[B, H, 4, 192, 16]` for `page_size=64, head_dim=192`; minimal `T=4, D=4, X=2` 5D addressing places `(t0,d0), (t0,d1), (t1,d0), (t1,d1)` at addresses 0-3 while preserving all 16 elements; MiMo-V2.5-Pro `192/128` padding math gives `33.33%` (V) and `16.67%` (K+V), TP8 fused-QKV `3,392` rows/rank, FP8 scale rows `216` vs flattened `212`, and `12` experts/rank under EP32; Ring AllReduce `2(P-1)/P` gives `1.00 / 1.50 / 1.75 / 1.875` and `EP/TP = k/2` crosses at `k=2`; CSA (`m=4`) and HCA (`m'=64`) yield `250,000` and `15,625` entries at 1M tokens and `64×` / `1024×` KV ratios (`4.19 MB` / `0.26 MB` vs `268.44 MB` at 128K) |
| `EvidenceParityTests` | 5 | decisive numbers for Results 1 to 4 appear verbatim in both EN and CN pages of `docs/EXPLANATION*.md` and the three chapter READMEs; every multi-digit or decimal number in the root `README.md` Results summary appears in those source files |

## What is not tested offline

- **GPU execution.** `standalone_csa_benchmark.py` raises `RuntimeError` without a CUDA GPU, and `gdn_kernel_benchmark.py` requires `flash-attn`, `fla`, and `triton` on CUDA. Both were measured on Azure `Standard_NC40ads_H100_v5` (1× NVIDIA H100 NVL 95 GB) on their original run dates (May 2026 for CSA/HCA and 1 March 2026 for Gated DeltaNet) and were not re-run during folder consolidation.
- **Git LFS payload contents when LFS objects are not pulled.** In a lightweight checkout, `Long-Context-Efficient-Attention/data/csa_benchmark_results.json` and `Gated-DeltaNet-Linear-Attention/results/benchmark_results.json` are Git LFS pointers; the offline suite checks valid pointer syntax or valid JSON, while numeric parity is checked against the chapter README tables.
- **ROCm / SGLang runtime paths and MiMo-V2.5-Pro serving.** `docs/EXPLANATION.md` and `KV-Cache-5D-Layout/` trace public SGLang source (`878fff156`) and public MiMo-V2.5-Pro `config.json` / SGLang PR `#23808`; no live cluster launch is executed by `tests/test_offline.py`.
