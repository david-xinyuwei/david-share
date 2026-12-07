# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in this folder proves, how to run the offline suite, what each test class asserts, and what is not tested without a GPU or network access.

## The three checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | folder structure, bilingual README and docs links, Python `ast.parse` syntax for all scripts, pure KV cache math in `scripts/kv_cache_calculator.py`, notebook JSON structure, TurboQuant script/data presence, and number parity between the root README and the source pages | live HuggingFace API responses or GPU runtime behavior |
| HuggingFace config sizing | `python scripts/kv_cache_calculator.py Qwen/Qwen3-8B` | Python + `requests` and HTTPS access to `huggingface.co` | the script fetches a live `config.json`, detects the attention architecture, and prints per-token and total KV cache memory | actual GPU memory allocation inside vLLM |
| Live GPU runs (vLLM, Transformers, TurboQuant) | commands in [Steps](../README.md#steps) | GPU VM (H100 NVL 95 GB or A100 80 GB), vLLM / Transformers / `lm-eval`, model weights | real VRAM allocation, throughput, and benchmark scores on your hardware and software stack | identical numbers on different GPU models, drivers, or engine versions |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 15 tests call no external service and require no GPU. They inject a lightweight stub for `requests` when importing `scripts/kv_cache_calculator.py` so the pure calculation functions execute offline.

| Test class | Tests | What it asserts |
|---|---|---|
| `TopicStructureTests` | 4 | the root README pair (`README.md`, `README-CN.md`), moved guide pair (`docs/EXPLANATION.md`, `docs/EXPLANATION_CN.md`), and testing pair (`docs/TESTING.md`, `docs/TESTING_CN.md`) exist and link back to the root README; all three merged chapters and their bilingual READMEs exist; both root READMEs have 4 questions and 4 linked results; every relative link and image target in the root and `docs/` pages exists on disk |
| `ScriptSyntaxAndCalculatorTests` | 5 | every `.py` file under the folder parses cleanly with `ast.parse`; `detect_architecture` classifies GQA, MLA, hybrid linear+attention, and hybrid Mamba configs; `compute_kv_cache` reproduces Qwen3-8B (144 KiB/token, 4.5 GiB at 32K, 18.0 GiB at 128K, 2.25 GiB in FP8, and 70.72 GiB for 514,944 tokens) and the four ~30B MoE models (3.00 / 1.65 / 0.625 / 0.19 GiB, reductions 45% / 79% / 94%); missing `hybrid_override_pattern` raises `ValueError` |
| `NotebookAndChapterAssetTests` | 2 | `KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb` is valid JSON containing the `HQQ` and `quanto` `nbits=4` cells for `gradientai/Llama-3-8B-Instruct-Gradient-1048k` (200 prompts, `max_new_tokens=1000`); `TurboQuant-Sub4bit-KV-Cache-Quantization/scripts/turboquant_accuracy_test.py` defines 30 MMLU and 20 GSM8K prompts plus all four `kv_cache_dtype` configs, and all 19 result files under `data/` exist |
| `EvidenceNumberParityTests` | 4 | every headline number reported in Results 1–4 of both `README.md` and `README-CN.md` appears verbatim in its owning source page (`docs/EXPLANATION.md`, `docs/EXPLANATION_CN.md`, and the three chapter READMEs) |

## What is not tested offline

- Fetching live `config.json` files from `huggingface.co` in `scripts/kv_cache_calculator.py`.
- Re-running vLLM 0.19.0 / 0.22.0 serving, `lm-eval` v0.4.12 (MMLU 14,042 questions and GSM8K 1,319 problems), or the Transformers HQQ/Quanto notebook on a GPU.
- Parsing the 19 Git LFS JSON blobs under `TurboQuant-Sub4bit-KV-Cache-Quantization/data/` when LFS objects have not been pulled into the local clone.
- Running the multi-turn network NVMe benchmark in `Network-Attached-KV-Cache/readme.md` (the script is embedded in that page and no `generate_multi_turn.json` dataset is bundled).
