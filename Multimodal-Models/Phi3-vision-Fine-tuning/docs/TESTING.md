# Testing

[中文](TESTING_CN.md) · back to the [README](../README.MD) · [中文 README](../README-CN.md)

This page says what the offline checks in this hub prove, how to run them, what each test class asserts, and what is not tested.

## The two checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline checks | `python -m unittest discover -s tests -v` | Python 3.10+ standard library only | Hub files and exact root filenames (`README.MD`, `README-CN.md`), all three unchanged chapter folders and READMEs, Python syntax and script contracts for the 5 chapter `.py` scripts, embedded Python syntax in `docs/EXPLANATION.md`, the `fix_mrz_country_code` helper logic, notebook JSON integrity and recorded outputs, and number parity between `README.MD` Results and source docs/chapters | That GPU training, Hugging Face downloads, or inference run in your environment |
| Live GPU training or inference | Commands under [Steps](../README.MD#steps) and each chapter README | Azure GPU VM (H100 NVL 94 GB or A100 80 GB), Hugging Face datasets/models, and chapter Python packages | End-to-end training convergence or inference outputs on your hardware and package versions | Not automated in CI |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 14 tests use the Python standard library only and make no network, Azure, or GPU calls.

| Test class | Tests | What it asserts |
|---|---:|---|
| `HubStructure` | 3 | `README.MD` (uppercase `.MD`), `README-CN.md`, all 4 `docs/` pages, all 13 root images, all 3 chapter folders (`SFT-Phi-4-mm/`, `Use-Unsloth-to-fine-tune-VLM/`, `Phi3-vision-Inference-on-Edge/`), their EN/CN READMEs, `requirements.txt` and notebook exist; `docs/*.md` backlinks match the root README pair |
| `ChapterScriptsASTAndContracts` | 4 | All 5 chapter `.py` scripts parse with `ast.parse`; `1phi3v.py` defines `run`, `_complete`, required `-m`/`--model_path` CLI argument and `FileNotFoundError` check; the 4 passport OCR scripts target the documented Hugging Face model IDs with `num_runs = 3` and deterministic decoding (`do_sample=False` or `temperature=0`); `fix_mrz_country_code` extracted from `Phi3-vision-Inference-on-Edge/README.MD` strips country-code prefixes (`USAGUPTA` -> `GUPTA`, `CHNWEI` -> `WEI`) while preserving plain surnames and bare country codes |
| `NotebookAndExplanationCodeIntegrity` | 2 | `Phi3-vision-Inference-on-Edge.ipynb` is valid JSON with 14 cells preserving recorded June 2024 outputs (`Wed Jun 26`, `v0.5.0.post1`, `7.7732 GB`, `2.96 seconds`); all 3 embedded Python blocks in `docs/EXPLANATION.md` parse cleanly and reference the documented Burberry dataset, `microsoft/Phi-3.5-vision-instruct` and `/root/phi35v-saved_models/best_model` |
| `EvidenceNumberParity` | 5 | `README.MD` and `README-CN.md` each list 4 questions and 4 results; key numbers for Results 1 to 4 appear verbatim in `docs/EXPLANATION.md`, `SFT-Phi-4-mm/readme.md`, `Use-Unsloth-to-fine-tune-VLM/readme.md`, and `Phi3-vision-Inference-on-Edge/README.MD`; every number in the `README.MD` Results list resolves to those source files |

## What is not tested offline

- Downloading Hugging Face datasets (`DBQ/Burberry.Product.prices.United.States`, `facebook/covost2`, `xmcmic/PMC-VQA`, `HuggingFaceM4/DocumentVQA`) or model checkpoints (`microsoft/Phi-3.5-vision-instruct`, `microsoft/Phi-4-multimodal-instruct`, `unsloth/Qwen2-VL-7B-Instruct`, `microsoft/Phi-3-vision-128k-instruct`).
- Running CUDA kernels, FlashAttention 2, Unsloth 4-bit training, vLLM serving, or ONNX Runtime GenAI inference.
- Metrics visible only in PNG screenshots (for example `0.11846` validation loss in `images/6.png` or `76,759 MiB` VRAM in `Use-Unsloth-to-fine-tune-VLM/images/4.png`), which are verified visually and cited by image path rather than parsed by text regex.
