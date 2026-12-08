# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page records what the hub's offline test suite and chapter validation scripts prove, how to run them, and what they do not prove.

## The checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Hub offline tests | `python -m unittest discover -s tests -v` | Python 3.10+ standard library only | all 7 chapter folders and EN/CN READMEs exist; all 24 chapter `.py` files parse cleanly; both notebooks are valid JSON with saved outputs; the numbers quoted in the root README Results list exist in the corresponding chapter files and JSON artifacts; the pure Python metric functions in `eval_asr_metrics.py` compute WER, CER, edit distance and hotword recall accurately | that Azure services, GPUs, Hugging Face downloads or third-party packages run in your environment |
| Chapter 7 local harness | `cd Qwen3-ASR-Training-Inference-Validation-on-Azure && python scripts/run_harness_tests.py` | Python 3.10+ standard library only (runs a local mock HTTP server on `127.0.0.1`) | compiles all scripts under Chapter 7 `scripts/`, exercises `eval_asr_metrics.py` CLI and checks `benchmark_endpoint.py` against mock HTTP 200 and HTTP 503 responses | real Qwen3-ASR model loading, GPU throughput or vLLM server startup |
| Chapter 7 repository check | `cd Qwen3-ASR-Training-Inference-Validation-on-Azure && python scripts/validate_public_repo.py` | Python 3.10+ standard library only | Chapter 7 JSON result files parse, required docs exist and public hygiene checks pass inside Chapter 7 | anything outside Chapter 7 |
| Live GPU / Azure runs (per chapter) | See each chapter's own README | Azure GPU VM (A10 / A100 / H100 NVL), Azure AI Language or Azure Speech / Foundry / OpenAI credentials, external datasets or Git LFS blobs | live model training, inference latency, PII detection, or streaming transcription on your own audio | not executed by this offline suite |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 17 tests call no cloud API, download no weights and require no GPU or third-party package.

| Test class | Tests | What it asserts |
|---|---:|---|
| `ChapterStructure` | 3 | all 7 chapter directories exist; every chapter keeps both its English and Chinese README non-empty; root README pair, testing docs, notebooks, Presidio Streamlit app, AMI `scores.md` (with 24 transcripts and 4 reference files), Voice Live HTML reference and Qwen3-ASR JSON evidence files exist and are non-empty |
| `PythonSyntaxAndNotebooks` | 2 | all 24 `.py` scripts across Chapter 4 (8 files) and Chapter 7 (16 files) parse with `ast.parse`; `STT-SFT/code.ipynb` (24 cells) and `voice-wake-word/Wake_Word_Hard_Negative_Mining.ipynb` (41 cells) are valid JSON containing code cells and saved outputs |
| `ChapterEvidenceParity` | 8 | chapter-by-chapter parity between the root README summary and source artifacts: Whisper notebook WER/split/runtime, wake-word counts/recall/ONNX speedup, VibeVoice 90 min / 4 speakers / 7.5 Hz / 20 GB specs, Presidio 7 operators and `0.35` threshold across 8 scripts, AMI 6-path WER and latency in `scores.md`, Voice Live 6 STT / 4 LLM-SLM classes / 6 TTS literals and 5 pipelines, Qwen3-ASR JSON metrics (FLEURS CER, CUDA Graph P50, 180 s collapse, LoRA CER, c32/c128/c256 sweeps, dataloader profile), plus automated check that every multi-digit/decimal number in `## Results` appears in chapter files |
| `AsrMetricsPureFunctions` | 4 | imports `Qwen3-ASR-Training-Inference-Validation-on-Azure/scripts/eval_asr_metrics.py` directly and checks exact-match zero WER/CER, Chinese punctuation stripping and CER arithmetic, English edit distance and empty-reference edge cases, and hotword recall filtering when a hotword is absent from the reference |

## What is not tested offline

- **Git LFS binary contents**: `Meeting-Transcription-AMI-English/clips/*.wav`, `manifest.json`, `scores.json` and `VibeVoice-TTS/2508.19205v1.pdf` are tracked with Git LFS and may remain pointer files until `git lfs pull` is run.
- **External datasets not stored in the repository**: `yashtiwari/PaulMooney-Medical-ASR-Data` (Chapter 1), the `.npy` feature arrays and 49.2-minute Santa Barbara test WAV (Chapter 2), and Hugging Face model weights (Chapters 1, 3, 7).
- **Live Azure services and GPU runtimes**: Azure AI Language (Chapter 4), Azure AI Foundry / Speech / OpenAI endpoints (Chapters 5 and 6), PyTorch / Transformers / vLLM / ONNX Runtime execution (Chapters 1, 2, 3, 7).
- **Screenshot pixel values**: values visible only inside screenshots (such as the 5 detected Chinese entities in `Chinese-PII-With-Azure-Speech-Service/1.webp` or the training table in `STT-SFT/images/wx-1bac982fb4b0.webp`, the same table as the saved output of `STT-SFT/code.ipynb`) are inspected manually rather than OCR-tested.
