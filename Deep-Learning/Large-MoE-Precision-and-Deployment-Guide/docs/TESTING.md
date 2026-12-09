# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page describes what each offline CI check and test suite in this directory proves, how to run them without GPUs or network access, and what remains outside offline verification. For per-attempt MI300X logs and the current validation status table, see [VALIDATION.md](../VALIDATION.md).

## The four CI checks

The GitHub Actions workflow `.github/workflows/large-moe-precision-guide-ci.yml` runs these four commands on `ubuntu-latest` and `windows-latest` with Node.js 22 (zero npm dependencies; requires Git LFS objects under `data/`):

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Metadata recomputation | `node tools/inspect.mjs` | Node.js 20+, `data/model-evidence.json` | Tensor payload bytes, GB, and GiB recompute cleanly from the 6 pinned per-dtype element counts, and source anomalies (`metadata_total_matches=false` on Nemotron BF16) are preserved | Peak VRAM, full download size, or GPU execution |
| Per-tensor header census | `node tools/census.mjs --table` | Node.js 20+, `data/tensor-census/*.json`, `data/model-evidence.json` | Every safetensors header in the Nemotron and Inkling BF16 snapshots classifies into known components with zero unmatched patterns and matches API-calculated payload bytes byte-for-byte | Compute dtype, kernel selection, or runtime cache dtype |
| Per-GPU weight budget | `node tools/budget.mjs --table` | Node.js 20+, `data/deployment-budget.json`, `data/tensor-census/*.json` | Per-GPU average weights and HBM headroom before KV cache, state, and workspaces follow arithmetically from observed tensor bytes and publisher GPU counts | Usable context length, concurrency, or parallel-topology support |
| Offline test suite | `node --test tests/inspect.test.mjs tests/census.test.mjs tests/mi300x.test.mjs tests/mxfp4.test.mjs` | Node.js 20+, pulled LFS files under `data/`, and the three related background folders linked by the READMEs | All 24 assertions below pass: matrix structure, bilingual link/reference alignment, table-layout guards, census parity, MI300X BF16 / MXFP4 / five-way / RCCL evidence parity, and figure provenance | Live inference, answer quality regression, long context, or fresh-VM replay |

## Offline test suites

Run all four suites from `Deep-Learning/Large-MoE-Precision-and-Deployment-Guide`:

```bash
node --test tests/inspect.test.mjs tests/census.test.mjs tests/mi300x.test.mjs tests/mxfp4.test.mjs
```

The 24 tests make no network calls and require no GPU. Each test reads the saved snapshots, projected run records, SVGs/PNGs, and Markdown pages directly. Measured on 2026-12-09 on a Windows VM with Node.js 24.19.0: 3 runs of the four CI checks (README step 1) took 2.10 s to 2.16 s.

| Test file | Tests | What it asserts |
|---|---:|---|
| `tests/inspect.test.mjs` | 9 | Covers all 6 original BF16/NVFP4 models and 3 partner FP8 releases; verifies 3 complete 25-row four-column component matrices with matching bilingual reference tags, resolved relative links and images, and SVG topology provenance hashes; enforces the 2026-11-02 table-layout guard (full column counts on all 6 comparison tables per README, no `<br>` splitting `<code>` identifiers, no empty `<code>` tags, no stacked two-column tables); checks packed U8 byte accounting, all 6 observed tensor payloads, retained Muse HTTP 401, Nemotron router exclusions vs NVFP4/FP8 expert rules, unknown-dtype rejection, revision refresh clearing stale config verification, and HTTP error propagation without reusing old data |
| `tests/census.test.mjs` | 4 | Verifies that both BF16 safetensors header censuses (`nemotron3ultra_bf16_77df655d.json`, `inkling_bf16_828496ee.json`) reproduce API-calculated payload bytes byte-for-byte with zero unclassified patterns; checks decisive component dtypes and tensor counts (Nemotron 48 F32 router correction biases and 49,152 routed-expert tensors; Inkling 128 fused expert tensors, `[2, 6144, 6144]` shared experts, 264 short-convolution kernels, and 128 F32 norm/bias scalars); rejects unclassified components or tampered totals |
| `tests/mi300x.test.mjs` | 9 | Recomputes request counts, finish reasons, TTFT/E2E medians and P95s, decode medians, per-round throughput, unit costs, two-node resource statistics, layout comparisons, inter-node InfiniBand rates, and single-token time budgets from projected files across all 4 five-way runs (Muse 2026-11-03, Qwen initial and 3,810-request recovery, and Muse 2026-11-04 website-selectable 2,286-request run); verifies `data/mi300x-run/summary.json` traceability and private-identifier redaction; checks Run 2 serving-probe table values and units, Nemotron and Inkling quoted figures, Muse v0.33.0 pass figures, no unsupported throughput/quality claims, cross-node RCCL probe values (`2.4 ms`, `52.4 GB/s`, `NCCL_NET_GDR_LEVEL=0`, default-RDMA `PROBE_EXIT=124`), and parallel-layout SVG/PNG and Azure icon SHA-256 hashes |
| `tests/mxfp4.test.mjs` | 2 | Verifies that Run 3 `data/mi300x-mxfp4/summary.json` traces back to projected `launch.json`, `first_response.json`, `08_perf.json`, and server logs for `lightseekorg/Inkling-MXFP4` and online-quantized Nemotron BF16 (both running `EMULATION` / `OCP_MXQuantizationEmulationTritonExperts`), that no private identifiers remain, that both READMEs quote every MXFP4 metric and both Muse rejection errors (`got quantization 'online'`, `requires the AITER_MXFP4_MXFP4 backend`) while marking Muse MXFP4 failed, and that the NVFP4 single-expert probe remains bounded inside `VALIDATION.md` / `VALIDATION_CN.md` |

## Live metadata refresh (outside offline CI)

```bash
node tools/inspect.mjs --live
```

This optional command queries the public Hugging Face model API for the 6 pinned model IDs without downloading weights or requiring credentials. If any request fails, it exits non-zero rather than falling back to the saved snapshot; when revisions change, it clears old quantization-configuration verification entries.

## What is not tested here

- **GPU execution and fresh-VM replay:** offline tests verify saved projections and figures, not live vLLM startup or an end-to-end replay of `scripts/mi300x/` on a fresh Azure `Standard_ND96isr_MI300X_v5` VM.
- **Unrun precision paths:** the 3 partner FP8 releases and full-model original NVFP4 checkpoints were not loaded on any GPU in this project.
- **Production acceptance:** business-task accuracy, MXFP4-vs-BF16 quality regression, real 32K long-context inputs, multimodal Muse inputs, GPU Direct RDMA tuning, and automatic Spot-eviction recovery remain unverified; see the status table in [VALIDATION.md](../VALIDATION.md#current-status).
