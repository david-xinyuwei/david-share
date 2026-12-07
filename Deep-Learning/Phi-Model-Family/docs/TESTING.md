# Testing

[中文](TESTING_CN.md) · back to the [README](../readme.md)

This page states what the offline checks in this folder verify, how to run them, what each test class asserts, and what is not tested.

## Checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline unit tests | `python -m unittest discover -s tests -v` | Python 3.10+ standard library only | Exact parameter and active-parameter math for `Phi-3.5-MoE-instruct`; static weight-memory formulas across BF16 and 4-bit group quantization; arithmetic consistency of the logged Phi-4 vLLM run and Phi-3 QLoRA loss table against `docs/EXPLANATION.md`; CLI execution of `examples/phi_model_specs.py`; exact root filenames and evidence parity in `readme.md` and `README-CN.md` | Live GPU quantization, vLLM inference, or training convergence on Hugging Face checkpoints |
| Worked example CLI | `python examples/phi_model_specs.py` | Python 3.10+ standard library only | The parameter, weight-memory, vLLM log, and fine-tuning summary prints cleanly with exit code 0 (supports `--json` for structured output) | Actual runtime VRAM overhead of third-party frameworks beyond the logged runs |

## Offline tests

```bash
python -m unittest discover -s tests -v
```

All 16 tests use only the Python standard library and make no network, GPU, or Azure calls.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestPhi35MoEArchitecture` | 3 | `compute_moe_parameter_counts()` computes `41,873,153,344` total parameters (`41.9B`) and `6,640,999,744` active parameters per token (`6.6B`) from the `Phi-3.5-MoE-instruct` `config.json` fields; those fields exist in `docs/EXPLANATION.md`; invalid head counts or expert counts raise `ValueError` |
| `TestQuantizationMemory` | 4 | `estimate_weight_memory()` computes BF16 and 4-bit group-quantized weight footprints (`4.125` bits/param symmetric Auto-Round, `4.15625` bits/param asymmetric AWQ) for Phi-4 (`14B`), Phi-3.5-MoE (`41.87B`), and Phi-3.5-mini (`3.82B`); Phi-3.5-MoE BF16 exceeds `80 GB` while 4-bit fits; invalid parameter counts, bit widths, or group sizes raise `ValueError` |
| `TestPhi4VllmLogParity` | 3 | `verify_phi4_vllm_log()` reproduces the logged `11.89 GiB` vLLM budget (`79.25 × 0.15 = 8.51 + 0.26 + 0.94 + 2.18`), `104` input + `1048` output = `1152` tokens, `1.58` requests/sec, and `260.01` tokens/sec; all 7 per-prompt token pairs and key log lines appear verbatim in `docs/EXPLANATION.md` |
| `TestFineTuningAndCli` | 3 | Phi-4 data mix totals `100%`; pre-training compute equals `40,320` H100 GPU-days (`1,920 × 21`); effective batch sizes match the documented QLoRA runs; the 4-row Phi-3 QLoRA loss table parsed from `docs/EXPLANATION.md` decreases monotonically from step `100` to `400`; `examples/phi_model_specs.py` exits 0 in both text and `--json` modes |
| `TestReadmeEvidenceParity` | 3 | Root `readme.md` (lowercase) and `README-CN.md` exist alongside `docs/EXPLANATION.md` and `docs/EXPLANATION_CN.md`; all decisive numbers summarized in both root README files trace verbatim to `docs/EXPLANATION.md` |

## What is not tested offline

- **GPU execution of article code listings.** Quantizing `microsoft/phi-4` with Intel `AutoRound`, serving 4-bit checkpoints in `vllm`, running 2-GPU `accelerate` `bf16` full fine-tuning, and running `bitsandbytes` / `optimum.gptq` / `autoawq` / `trl` QLoRA require NVIDIA GPUs (`H100` or `A100` 80 GB in the recorded runs), Hugging Face model downloads, and datasets not stored in this repository.
- **Private CSV data.** The Phi-4 full fine-tuning listing references `/root/Phi3.5_20241031_1question.csv`, which is not included in this repository.
- **Screenshot OCR.** Numbers taken from screenshots (`images/1.png`, `images/6.png`, `images/8.png`, `images/phi35_sft_gpu.png`, `images/phi35_sft_results.png`, `images/wx-7e259c30c48f.webp`, `images/wx-c70a2cccdf05.webp`) were verified visually rather than parsed programmatically by `test_offline.py`.
