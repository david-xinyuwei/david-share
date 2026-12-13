# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page documents what the offline test suite checks, how the repository scripts relate to the benchmark results, and what cannot be verified without NVIDIA H100/A100 GPU hardware.

## The checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline verification suite | `python -m unittest discover -s tests -v` | Python 3.10+ (standard library only; no GPU or network) | All 7 Python scripts in `benchmarks/` and `torch-compile-tryon/` parse cleanly; documented script configs, compile flags, and CLI arguments match source ASTs; pure-stdlib `encode_image` in `benchmarks/sglang_test.py` round-trips bytes; every saved image has valid PNG/JPEG magic bytes; no `<img>` lacks `alt` text and no relative link is broken across README and `docs/`; headline numbers match `docs/RESULTS.md` and `torch-compile-tryon/README.md` | That GPU inference runs at the recorded latency or produces identical pixels on a new environment |
| Root H100 benchmark scripts | `cd benchmarks && python diffusers_baseline.py` (or `vllm_omni_baseline.py`, `diffusers_compile.py`, `sglang_test.py`) | NVIDIA H100/A100 80 GB+, CUDA 12.4+, `diffusers` PR #12987, `Qwen/Qwen-Image-Edit-2511` weights, plus `vllm-omni` or an SGLang server on port `30000` | End-to-end inference timing and generated output image on your GPU | Multi-GPU `TP=2`, `Cache-DiT`, `FA3` vs `TORCH_SDPA`, or Stage-12 LoRA numbers (their driver scripts are not committed) |
| Merged A100 `torch.compile` chapter scripts | `cd torch-compile-tryon && python benchmark_eager.py ...` / `benchmark_compile.py ...` / `benchmark_dynamic_test.py ...` | NVIDIA GPU 24 GB+ (tested on Azure `Standard_NC24ads_A100_v4`, A100 80 GB PCIe), `torch==2.5.0`, `diffusers>=0.36.0` | Reproducibility of BF16 Eager vs `torch.compile` (`dynamic=None` vs `dynamic=True`) on VITON-HD `768x1024` | TensorRT, FlashAttention 2, resolution-cache switching, or Test3 8-button prompt sweeps |

## Offline tests

```bash
python -m unittest discover -s tests -v
```

The 20 tests use only the Python standard library and call no GPU, CUDA driver, Azure API, or Hugging Face endpoint.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestBenchmarkScripts` | 7 | All 4 scripts in `benchmarks/` exist and pass `ast.parse`; `diffusers_baseline.py` keeps `Qwen/Qwen-Image-Edit-2511`, `STEPS=40`, `SEED=1`, `WARMUP_RUNS=2`, `TIMED_RUNS=3`, and `QwenImageEditPlusPipeline`; `vllm_omni_baseline.py` uses `bfloat16` on `cuda` with `40` steps and `SEED=1`; `diffusers_compile.py` calls `torch.compile(..., mode="default", dynamic=None)`; `sglang_test.py` keeps `SERVER_URL="http://localhost:30000"` and its pure `encode_image` helper round-trips binary data; the image-filename gaps (`model.jpg`, `garment_input.jpg`) and `FluxFillPipeline` note are disclosed; both `requirements.txt` files declare the core packages |
| `TestTorchCompileTryonChapter` | 5 | Merged `torch-compile-tryon/` keeps `README.md`, `README-CN.md`, `requirements.txt`, `LICENSE`, and all 3 `benchmark_*.py` scripts passing `ast.parse`; `benchmark_eager.py` and `benchmark_compile.py` keep `768x1024`, `40` steps, and `guidance_scale=1.0`; `benchmark_compile.py` sets `dynamo.config.suppress_errors = True` and defaults `--compile_mode` to `"default"`; `benchmark_dynamic_test.py` keeps its `CONFIG` and `--skip_*` CLI switches; all 6 key chapter images exist and are non-empty |
| `TestImageAssetsAndLinks` | 3 | Every image file under `images/` starts with valid PNG (`\x89PNG\r\n\x1a\n`) or JPEG (`\xff\xd8\xff`) magic bytes; every `<img>` in `README.md`, `README-CN.md`, `docs/RESULTS.md`, `docs/RESULTS_CN.md`, `docs/TESTING.md`, and `docs/TESTING_CN.md` has non-empty `alt` text; every relative link and image target in those 6 pages resolves to an existing file or folder |
| `TestEvidenceNumberParity` | 5 | Headline latencies, speedups, percentage changes, `TP=2` trimmed-mean arithmetic (`[17.63, 17.74, 17.82, 17.98, 18.11]` → `17.85 s`), `FA3` vs `TORCH_SDPA` (`29.68 s` vs `37.65 s`, `PSNR 45.38 dB`), Stage-12 SSIM gains and `15.75x` ratio, `diffusers` batch `1`/`2`/`4` throughput (`0.1254`–`0.1256 img/s`), prompt timings, and `torch-compile-tryon/` A100 figures match across `README.md`, `README-CN.md`, `docs/RESULTS.md`, and `torch-compile-tryon/README.md` |

## Preserved script gaps and what is not tested

All files inside `benchmarks/` and `torch-compile-tryon/` are kept unchanged from the original benchmark commits. Known gaps verified during offline inspection:

- **Missing runner and driver scripts.** The archived Quick Start mentioned `benchmarks/run_all.sh`, which is not in the repository. Separate scripts for `vLLM-Omni + Cache-DiT`, `FA3` vs `TORCH_SDPA`, `vLLM-Omni TP=2`, and the 1 March 2026 Stage-12 LoRA matrix are not committed; their evidence consists of the saved tables and run logs in [`docs/RESULTS.md`](RESULTS.md). Of their output images only the `Cache-DiT` one remains in `images/`, because the other tests ran on photos that are not licensed for redistribution.
- **Image path mismatches in `benchmarks/`.** `diffusers_baseline.py` and `vllm_omni_baseline.py` open `../images/model.jpg` and `../images/garment.jpg`, whereas `images/` holds `model_input.jpg` and `00736_00.jpg`. `diffusers_compile.py` and `sglang_test.py` open `../images/garment_input.jpg`, which is also absent. Step 3 of the [README](../README.md#3-run-the-root-h100-benchmark-scripts) documents copying those files locally before running.
- **Pipeline class and dependency pin mismatches.** `benchmarks/diffusers_compile.py` imports `FluxFillPipeline` with `guidance_scale=4.0` instead of `QwenImageEditPlusPipeline`, and root `requirements.txt` pins `diffusers==0.32.2` instead of `PR #12987`.
- **Chapter log and script discrepancies in `torch-compile-tryon/`.** `benchmark_dynamic_test.py` has a leading space before `#!/usr/bin/env python3` and sets `num_inference_steps=50` / `guidance_scale=6.0` in `CONFIG` while its docstring notes `40` steps / `cfg=1.0`. The chapter README example log lists 3 runs (`56.18 s`, `55.48 s`, `56.35 s`) with `55.48 s` reported as average (arithmetic mean is `56.00 s`), and `README-CN.md` has a trailing extra `)` on one image link.
- **Not tested offline.** No GPU inference, CUDA Graph capture, `vllm-omni` server startup, SGLang HTTP request, or image SSIM/PSNR recomputation is executed by `tests/test_offline.py`.
