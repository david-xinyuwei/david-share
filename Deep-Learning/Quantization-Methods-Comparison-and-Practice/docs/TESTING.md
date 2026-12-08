# Testing

[中文](TESTING_CN.md) · back to the [README](../readme.md) · [中文 README](../README-CN.md)

This page says what each check in this folder proves, what the offline tests assert, and what requires a GPU VM to verify.

## Checks in this folder

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | all Python scripts in the chapter folders parse as valid Python with their documented constants; the BitNet, VPTQ, NVFP4 and 4-bit threshold calculations match the published numbers; key numbers in `readme.md` and `README-CN.md` appear in the underlying chapter files; relative links and images resolve | GPU runtime performance, Hugging Face model downloads, or quantization accuracy on live weights |
| Ultra-low-bit environment check | `bash Ultra-Low-Bit-Quantization-Experiments/scripts/00_check_environment.sh` | Linux GPU VM (≥40 GB VRAM for 14B, ≥70 GB for 32B) and Python 3.10+ | `nvidia-smi`, VRAM, disk space (≥100 GB) and required packages (`torch`, `transformers`, `vllm`) are ready before running evaluation | model accuracy or quantization quality |
| NVFP4 H100 end-to-end validation | `python3 NVFP4/end_to_end_nvfp4.py` | NVIDIA GPU (tested on H100 NVL 94 GB), CUDA 12.8, packages in `NVFP4/requirements.txt`, Hugging Face access to `meta-llama/Llama-3.1-8B-Instruct` | quantizes W4A16 and W4A4 checkpoints and measures vLLM throughput and `transformers` memory compression on the local GPU | Blackwell native FP4 Tensor Core throughput |
| 4-bit threshold evaluation | `bash Ultra-Low-Bit-Quantization-Experiments/scripts/phase2_100samples.sh` | NVIDIA A100 80 GB (or equivalent), `lm-eval`, `bitsandbytes`, Hugging Face access | reproduces 0-shot `mmlu_abstract_algebra` (`--limit 100`) accuracy across `Qwen2.5-0.5B` through `32B-Instruct` (original vs `unsloth/*-bnb-4bit`) | accuracy on other MMLU subjects, larger sample sizes, or AWQ/GPTQ |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 16 tests call no network endpoint, import no GPU libraries (`torch`, `vllm`, `llmcompressor`, `transformers`), and run in under 1 second.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestScriptSyntaxAndConfig` | 5 | `NVFP4/end_to_end_nvfp4.py`, `01_quantize_models.py` and `03_analyze_results.py` parse via `ast`; `end_to_end_nvfp4.py` pins `meta-llama/Llama-3.1-8B-Instruct` and 16 calibration samples; `01_quantize_models.py` defines the 6 `Qwen2.5` sizes with `group_size=128`, `bits=4`; `03_analyze_results.py` defines the 6 model sizes, `10B` threshold and `0.95` fidelity threshold; core bash scripts exist with expected CLI flags |
| `TestQuantizationFormulas` | 4 | BitNet 2×2 `RoundClip` worked example yields `gamma=0.4` and `[[1, -1], [1, 0]]`; VPTQ bit-width formula reproduces 1.0, 2.0, 0.5 and 3.0 bits/weight and `26.25 GB` for 70B at 3 bits; NVFP4 storage density (`4.5` bits/value) and reported speedup/compression ratios (`1.49×`, `1.54×`, `2.66×`, `2.35×`) match the raw figures; Qwen2.5 4-bit accuracy deltas match `-8%` to `+1%`, confirm `7B` loses more than `3B`, and place ≥95% fidelity at `14B` |
| `TestEvidenceParity` | 4 | every vLLM 0.5.4 throughput and weight-memory figure plus the 72B `5037.20` s tuning time appear in [EXPLANATION.md](EXPLANATION.md); quoted NVFP4 H100 and Blackwell numbers appear in `NVFP4/readme.md`; quoted VPTQ and threshold-experiment numbers and dates appear in `Ultra-Low-Bit-Quantization-Experiments/readme.md`; `results/fidelity_data.json` is present as either a valid JSON list or an intact Git LFS pointer |
| `TestRepositoryStructureAndLinks` | 3 | root filenames stay `readme.md` and `README-CN.md`; `docs/` EN/CN pairs and chapter READMEs exist; every relative link and `<img>` path across the root README pair and `docs/` pages resolves on disk; key result numbers match across `readme.md` and `README-CN.md` |

## What is not tested offline

- **GPU execution and kernel selection.** Whether `vLLM` selects `gptq_marlin`, `awq_marlin`, or `compressed-tensors` on your current CUDA driver and GPU architecture can only be verified on the target GPU.
- **Uncommitted raw logs and Git LFS objects.** Raw logs referenced in `Ultra-Low-Bit-Quantization-Experiments/readme.md` (`logs/phase2_*.log`) and `NVFP4/readme.md` (`benchmarks.md`, `H100_Test_Results.md`) are not stored in this repository. `Ultra-Low-Bit-Quantization-Experiments/results/fidelity_data.json` is tracked with Git LFS; without `git lfs pull`, the test only verifies the pointer header.
- **Historical package pins.** `Ultra-Low-Bit-Quantization-Experiments/requirements.txt` contains conflicting duplicate version lines (`lm-eval==0.4.9.2` vs `0.4.5`; `accelerate==1.3.0` vs `0.34.0`) left unchanged from the original chapter folder.
