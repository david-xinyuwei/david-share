# Speech Models on Azure: Whisper Fine-Tuning, Wake Words, VibeVoice TTS, Chinese PII, AMI Meeting Transcription, Voice Live and Qwen3-ASR

[![Chapters](https://img.shields.io/badge/chapters-7%20speech%20workloads-0078D4)](#purpose)
[![Models](https://img.shields.io/badge/models-Whisper%20%C2%B7%20VibeVoice%20%C2%B7%20MAI--Transcribe--2%20%C2%B7%20Qwen3--ASR-0078D4)](#results)
[![Hardware](https://img.shields.io/badge/hardware-Azure%20A10%20%C2%B7%20A100%20%C2%B7%20H100%20NVL-0078D4)](#steps)
[![Recorded](https://img.shields.io/badge/recorded-2024--06%20to%202026--10-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-17%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README_CN.md)

## Purpose

Building a speech stack on Azure usually spans separate engineering tasks: domain speech-to-text fine-tuning, low-false-positive wake-word detection, long-form multi-speaker synthesis, Chinese PII masking with local restoration, far-field meeting transcription selection, real-time Voice Live API wiring, and open-weight ASR training and serving on GPUs. This topic hub brings seven speech chapters together, one question each:

1. How does fine-tuning `openai/whisper-medium` on medical speech affect validation loss and word error rate across 500 steps? See [STT-SFT](STT-SFT/).
2. How can you mine hard negatives for a wake-word detector when a trained baseline already outputs all zeros on test audio, and how much faster is ONNX Runtime than PyTorch? See [voice-wake-word](voice-wake-word/).
3. How does Microsoft VibeVoice synthesize long, multi-speaker dialogue, and what Azure GPU memory does `VibeVoice-7B` require? See [VibeVoice-TTS](VibeVoice-TTS/).
4. How do you detect, mask and reversibly restore Chinese PII in transcripts with Microsoft Presidio and Azure AI Language? See [Chinese-PII-With-Azure-Speech-Service](Chinese-PII-With-Azure-Speech-Service/).
5. Across six Azure speech paths on far-field English AMI meeting clips, which achieves the lowest word error rate and fastest streaming latency? See [Meeting-Transcription-AMI-English](Meeting-Transcription-AMI-English/).
6. Which STT, LLM/SLM and TTS components can Azure Voice Live combine, and which exact JSON literals separate native voices from external Azure Speech synthesis? See [Azure-Voice-Live](Azure-Voice-Live/).
7. How do Qwen3-ASR accuracy, long-audio chunking, fine-tuning precision/methods and vLLM/SGLang/TensorRT-LLM serving perform on one Azure H100 NVL (95 GB)? See [Qwen3-ASR-Training-Inference-Validation-on-Azure](Qwen3-ASR-Training-Inference-Validation-on-Azure/).

The answers are under [Results](#results). To check out the folder, run the 17 offline checks described in [docs/TESTING.md](docs/TESTING.md), or enter any chapter's workflow, follow the [Steps](#steps). Voice agents built on the Voice Live API are listed under [AI Agents: voice agents](../../Agents/README.md#voice-agents).

Four things to know before you start:

- **Consolidation and dates:** each of the seven chapters was a standalone repository until 7 December 2026 and was moved here with its files unchanged. Dates span 2024-06 (Chapter 4's [first commit](https://github.com/david-xinyuwei/david-share/commit/560dc60a57e138d0aba7bc6879990aa1b275af24)) to 2026-10; model versions, packages and numbers belong to each chapter's recorded date.
- **Preview and usage boundaries:** Chapter 1 medical fine-tuning is not for clinical diagnosis or commercial use; Chapter 3 VibeVoice is for research and education only; Chapter 6 references Voice Live API `2026-01-01-preview` with no latency benchmarks or binding pricing quotes; Chapter 5 ran one pass per model, so WER gaps below roughly 1 percentage point are unresolved.
- **Offline vs live requirements:** the hub's 17 `unittest` checks and Chapter 7's local harness need only Python 3.10+ standard library. Live training or serving runs require the GPUs or Azure services listed under [Steps](#steps).
- **Git LFS and external data:** AMI `.wav` clips, `manifest.json`, `scores.json` (Chapter 5) and `2508.19205v1.pdf` (Chapter 3) are tracked via Git LFS; datasets and model weights for Chapters 1, 2, 3 and 7 are downloaded or prepared separately.

## Results

Seven results, in chapter order:

1. [Medical Whisper fine-tuning reaches 12.58% WER at step 200](#result-1-medical-whisper-fine-tuning-reaches-1258-wer-at-step-200): fine-tuning `openai/whisper-medium` on 5,895 training rows and 381 test rows for 500 steps (3,014.6 s) lowered validation WER from 15.59% at step 100 to 12.58% at step 200, then rose to 16.03% at step 500 as training loss fell to 0.012300.
2. [Untrained-model hard negative mining keeps 0 false positives with 5.16x ONNX speedup](#result-2-untrained-model-hard-negative-mining-keeps-0-false-positives-with-516x-onnx-speedup): mining 46 uncertain windows (0.6% added data, 8,070 total samples) from 11,812 windows across 49.2 minutes of test audio kept 0 false positives at threshold 0.3 with 99.22% validation recall (2.57 s training), and ONNX export (341.07 KB) ran at 0.0175 ms/sample vs 0.0905 ms/sample in PyTorch (5.16x faster).
3. [VibeVoice targets 90-minute 4-speaker synthesis and VibeVoice-7B fits on one Azure A10](#result-3-vibevoice-targets-90-minute-4-speaker-synthesis-and-vibevoice-7b-fits-on-one-azure-a10): `VibeVoice-1.5B` (65,536-token context) and `VibeVoice-7B` (32,768-token context) synthesize 24 kHz audio through a 7.5 Hz acoustic tokenizer (3200x compression); `VibeVoice-7B` needs about 20 GB VRAM and ran on Azure A10 and A100 GPU VMs.
4. [Presidio plus Azure AI Language adds reversible Chinese PII masking across 7 operators](#result-4-presidio-plus-azure-ai-language-adds-reversible-chinese-pii-masking-across-7-operators): the 8-script Streamlit app wires Azure AI Language (Azure Global and China 21V) into Microsoft Presidio with 7 operators (including reversible `encrypt`) at default acceptance threshold 0.35, masking 5 entities on the Chinese test sentence.
5. [MAI-Transcribe-2 leads six Azure paths on far-field AMI English meetings at 15.8% WER](#result-5-mai-transcribe-2-leads-six-azure-paths-on-far-field-ami-english-meetings-at-158-wer): across 4 clips (282 s, 930 normalized reference words) on 2 October 2026, `MAI-Transcribe-2` (`mai-batch`) scored 15.8% WER (147 / 930, median 6.707 s whole-file) and `MAI-Transcribe-2-Streaming` (`mai-stream`) led streaming at 17.7% WER (165 / 930), 0.789 s median first text and 0.442 s median final text after audio end.
6. [Azure Voice Live maps 6 STT values, 4 LLM/SLM classes and 6 voice types across 5 pipelines](#result-6-azure-voice-live-maps-6-stt-values-4-llmslm-classes-and-6-voice-types-across-5-pipelines): under API `2026-01-01-preview`, only `azure-speech` supports Phrase List and Custom Speech (up to 10 locales), `voice.type` splits into 2 native voice types (10 OpenAI and 30 Azure Realtime voices) and 4 external Azure Speech synthesis types, forming 5 Azure Speech entry points and 5 reference pipelines.
7. [Qwen3-ASR on one H100 NVL reaches 7.09% FLEURS CER and 69 ms P50 with vLLM CUDA Graph](#result-7-qwen3-asr-on-one-h100-nvl-reaches-709-fleurs-cer-and-69-ms-p50-with-vllm-cuda-graph): on 200 FLEURS Chinese samples, `Qwen3-ASR-0.6B` scored 7.74% CER and `1.7B` scored 7.09%; 180 s direct audio collapsed to 16 characters; FP32 decoder LoRA (0.78% params) reached 5.48% CER on 80 samples while BF16 produced NaN; vLLM CUDA Graph ON cut short-audio P50 from 522 ms (Transformers) and 369 ms (vLLM eager) to 69 ms (about 5x over eager), peaking at concurrency 32 (395 ms P50, 74.9 req/s, 100% success) on 8–16 s audio.

Where they come from: every number comes from the seven unchanged chapters moved into this hub on 7 December 2026 — [STT-SFT/code.ipynb](STT-SFT/code.ipynb) (run on 5 October 2024), [voice-wake-word/README.md](voice-wake-word/README.md) ([committed 18 November 2025](https://github.com/david-xinyuwei/david-share/commit/4a6527b1b5b65adf3bd26d4a21fe381b59702dbb)), [VibeVoice-TTS/](VibeVoice-TTS/) ([committed 4 September 2025](https://github.com/david-xinyuwei/david-share/commit/dfa2d10b924cb22a8f31150b5b033757314d2cfe)), [Chinese-PII-With-Azure-Speech-Service/code/presidio_streamlit.py](Chinese-PII-With-Azure-Speech-Service/code/presidio_streamlit.py) ([committed 23 June 2024](https://github.com/david-xinyuwei/david-share/commit/492a2e97d78e0aaeea5dfac24d7b5ca83bc0d6ea)), [Meeting-Transcription-AMI-English/scores.md](Meeting-Transcription-AMI-English/scores.md) (measured 2 October 2026), [Azure-Voice-Live/README.md](Azure-Voice-Live/README.md) (committed 12 August 2026) and [Qwen3-ASR-Training-Inference-Validation-on-Azure/README.md](Qwen3-ASR-Training-Inference-Validation-on-Azure/README.md) with raw JSON outputs under `results/` (measured 24–26 June 2026). Offline parity checks are documented in [docs/TESTING.md](docs/TESTING.md).

### Result 1: Medical Whisper fine-tuning reaches 12.58% WER at step 200

In the 5 October 2024 notebook run ([STT-SFT/code.ipynb](STT-SFT/code.ipynb), cell 18), `openai/whisper-medium` trained with `Seq2SeqTrainer` (`fp16=True`, batch size 32, learning rate `1e-5`, 500 steps, total runtime 3,014.6 s / 44:19 in progress bar) on `yashtiwari/PaulMooney-Medical-ASR-Data` (5,895 training rows, 381 test rows):

| Step | Training loss | Validation loss | Validation WER (%) |
|---:|---:|---:|---:|
| 100 | 0.485900 | 0.194520 | 15.59 (raw 15.592566) |
| 200 | 0.103700 | 0.084928 | 12.58 (raw 12.575428) |
| 300 | 0.055800 | 0.063316 | 17.38 (raw 17.378711) |
| 400 | 0.024400 | 0.063065 | 13.76 (raw 13.758146) |
| 500 | 0.012300 | 0.057704 | 16.03 (raw 16.027034) |

Scope limits: cell 2 of [STT-SFT/code.ipynb](STT-SFT/code.ipynb) assigns the upstream dataset's `test` split to `train` (5,895 rows) and `train` split to `test` (381 rows); `STT-SFT/images/wx-1bac982fb4b0.webp` is a screenshot of the same training table as cell 18 (WER 15.592566 at step 100, 16.027034 at step 500). Not for clinical or commercial use.

### Result 2: Untrained-model hard negative mining keeps 0 false positives with 5.16x ONNX speedup

In [voice-wake-word](voice-wake-word/) ([committed 18 November 2025](https://github.com/david-xinyuwei/david-share/commit/4a6527b1b5b65adf3bd26d4a21fe381b59702dbb)), a 3-layer `SimpleFCN` (87,137 parameters, 28 × 96 mel input) trained for `"turn on the office lights"` already scored all zeros on 49.2 minutes of Santa Barbara test audio (11,812 windows), leaving no errors for a trained model to mine. Scanning with an untrained random-weight `SimpleFCN` (scores 0.2670 to 0.9992) surfaced 46 uncertain windows (score 0.3 to 0.5, 0.4% of test windows) as hard negatives:

<img src="voice-wake-word/model_test_results.png" width="900" alt="Two stacked confidence-score plots over the test audio, with a time axis from 0 to 3,000 seconds and a red dashed threshold line at 0.3: the top plot, titled Baseline Model: NO Hard Negatives (8703 FP @ 0.3), has scores spread from 0.0 to 1.0; the bottom plot, titled Enhanced Model: WITH Hard Negatives (0 FP @ 0.3), has every score flat at 0.00 on a 0 to 0.30 axis.">

What the figure shows: confidence scores of the baseline (top) and the enhanced (bottom) `SimpleFCN` across the 2,952-second (49.2-minute) test audio, which contains no wake word. The plot titles print 8703 false positives at threshold 0.3 for the baseline and 0 for the enhanced model. The figure comes from the earlier run that the Results Summary cell of `voice-wake-word/Wake_Word_Hard_Negative_Mining.ipynb` records (348 hard negatives, 8,703 baseline false positives), not from the run in the table below, in which both models scored 0 false positives at every threshold from 0.1 to 0.6. Author's chart from [voice-wake-word/README.md](voice-wake-word/README.md).

| Model | Samples | False positives @ 0.3 | Validation recall @ 0.3 | Training time (10 epochs) | Inference (ONNX vs PyTorch) |
|---|---:|---:|---:|---:|---|
| Baseline | 8,024 | 0 | 99.38% | 2.63 s | — |
| Enhanced (+46 hard negatives) | 8,070 | 0 | 99.22% | 2.57 s | 0.0175 ms vs 0.0905 ms/sample (5.16x, 341.07 KB ONNX, diff < 1e-6) |

Scope limits: training `.npy` arrays and the 49.2-minute `.wav` test audio are not shipped in the repository; see [voice-wake-word/DATA_REQUIREMENTS.md](voice-wake-word/DATA_REQUIREMENTS.md) (note that file still cites 348 hard negatives from an earlier run, while the saved notebook and README use 46).

### Result 3: VibeVoice targets 90-minute 4-speaker synthesis and VibeVoice-7B fits on one Azure A10

[VibeVoice-TTS](VibeVoice-TTS/) ([committed 4 September 2025](https://github.com/david-xinyuwei/david-share/commit/dfa2d10b924cb22a8f31150b5b033757314d2cfe)) documents Microsoft's Qwen2-based dual-tokenizer + 4-layer Next-Token Diffusion TTS architecture and Azure GPU Gradio PoC runs:

| Variant | LLM layers | Hidden size | Context window | Audio & tokenizer specs | Azure GPU PoC recorded |
|---|---:|---:|---:|---|---|
| VibeVoice-1.5B | 28 | 1,536 | 65,536 tokens | 24 kHz, ~7.5 Hz acoustic σ-VAE (3200x compression, 64-d) + 128-d semantic tokenizer; up to 90 min, 4 speakers | Architecture documented |
| VibeVoice-7B | 28 | 3,584 | 32,768 tokens | Same dual-tokenizer + 4-layer diffusion head (10–20 inference steps, CFG ~1.3) | ~20 GB VRAM; ran on Azure A10 (2- and 3-speaker Chinese) and A100 (EN/ZH) |

Scope limits: best quality is in English and Chinese; overlapping speech and non-speech audio are unsupported; demo video embeds in the chapter README use `<resource-id>` placeholders; research and educational use only.

### Result 4: Presidio plus Azure AI Language adds reversible Chinese PII masking across 7 operators

[Chinese-PII-With-Azure-Speech-Service](Chinese-PII-With-Azure-Speech-Service/) ([committed 23 June 2024](https://github.com/david-xinyuwei/david-share/commit/560dc60a57e138d0aba7bc6879990aa1b275af24)) pairs Azure AI Language (available in Azure Global and China 21V) as the Chinese NER recognizer with Microsoft Presidio for local de-identification and restoration after LLM calls:

<img src="Chinese-PII-With-Azure-Speech-Service/3.png" width="900" alt="Findings table of the Presidio Streamlit demo with the columns Entity type, Text, Start, End and Confidence: rows 0 to 7 list CREDIT_CARD, CRYPTO, EMAIL_ADDRESS and IBAN_CODE at confidence 1, PHONE_NUMBER (212) at 0.9998, PERSON Johnson and PERSON David at 0.9997, and DATE_TIME 18 at 0.9993, with the last row cut off.">

What the figure shows: the Findings table that Presidio returns for the English example text in `Chinese-PII-With-Azure-Speech-Service/code/demo_text.txt` (the Start and End offsets match that file): entity type, matched text, character offsets and confidence. It is a screenshot of the Presidio Streamlit demo, placed in [Chinese-PII-With-Azure-Speech-Service/](Chinese-PII-With-Azure-Speech-Service/) without a source line.

- **Implementation:** 8 Python scripts under `code/`, offering 7 operators (`redact`, `replace`, `synthesize`, `highlight`, `mask`, `hash`, `encrypt`) and 6 default NER backend options at default acceptance threshold `0.35` ([code/presidio_streamlit.py](Chinese-PII-With-Azure-Speech-Service/code/presidio_streamlit.py)).
- **Chinese sample result (`1.webp`, `mask`):** masked 5 spans on the Sun Wukong test sentence: both names, the phone number, the last 9 of the 11 bank card digits and the 15 characters before `xiyouji.com`. The screenshot shows no threshold, entity types or scores (not recorded).

Scope limits: no quantitative Chinese precision/recall benchmark is stored in the chapter; accuracy relies on manual inspection of the Chinese and English screenshots (`1.webp`, `2.webp`).

### Result 5: MAI-Transcribe-2 leads six Azure paths on far-field AMI English meetings at 15.8% WER

Measured on 2 October 2026 across 4 single-distant-microphone AMI test clips (282 s total, 4 speakers per clip, 7%–10% overlap, 930 normalized reference words via `EnglishTextNormalizer`, one pass per model; raw tables in [Meeting-Transcription-AMI-English/scores.md](Meeting-Transcription-AMI-English/scores.md)):

| Model | Arm | WER (all clips) | Errors / ref words | First text (s, median) | Final after audio end (s, median) | Whole-file request (s, median) |
|---|---|---:|---|---:|---:|---:|
| MAI-Transcribe-2 | `mai-batch` | 15.8% | 147 / 930 | — | — | 6.707 |
| MAI-Transcribe-2-Streaming | `mai-stream` | 17.7% | 165 / 930 | 0.789 | 0.442 | — |
| gpt-transcribe | `gpt-batch` | 20.5% | 191 / 930 | — | — | 7.707 |
| gpt-live-transcribe | `gpt-live` | 21.3% | 198 / 930 | 2.795 | 1.255 | — |
| Azure AI Speech Fast Transcription | `fast-en` | 22.4% | 208 / 930 | — | — | 7.777 |
| Azure AI Speech real-time | `speech-rt` | 24.8% | 231 / 930 | 3.744 (not comparable) | 0.583 | — |

Scope limits: single pass per model on 4 English clips (treat differences below ~1 WER point as unresolved); `speech-rt` emitted delayed first events for an unidentified reason, so its first-text timing is not comparable with the other streaming paths.

### Result 6: Azure Voice Live maps 6 STT values, 4 LLM/SLM classes and 6 voice types across 5 pipelines

[Azure-Voice-Live/README.md](Azure-Voice-Live/README.md) and its offline single-file HTML ([azure-voice-live-components.html](Azure-Voice-Live/azure-voice-live-components.html)), built against API `2026-01-01-preview` (committed 12 August 2026), map every component across listen, think and speak:

| Layer | JSON / WebSocket field | Count | Key API literals and rules |
|---|---|---:|---|
| 1. Listen (STT) | `input_audio_transcription.model` | 6 | `azure-speech` (default; only model with Phrase List and Custom Speech up to 10 locales), `mai-transcribe`, `whisper-1`, `gpt-4o-transcribe`, `gpt-4o-mini-transcribe`, `gpt-4o-transcribe-diarize`; all transcribe asynchronously after buffer commit |
| 2. Think (LLM/SLM) | `?model=` | 4 classes | GPT-Realtime LLM, Azure-Realtime LLM, `phi4-mm-realtime` SLM (audio input, external TTS required), and text-only LLMs/SLMs (both STT and TTS required) |
| 3. Speak (TTS) | `voice.type` | 6 | 2 native voice types (`openai`: 10 voices with exclusive `instructions`; `azure-realtime-native`: 30 voices, default `ava`) vs 4 external Azure Speech synthesis types (`azure-standard`, `azure-custom`, `azure-personal`, `avatar-voice-sync`) |

Scope limits: preview API `2026-01-01-preview` may change; `phi4-mm-realtime` lacking native speech output is inferred from documentation wording and billing structure; no latency measurements are included; billing tiers (`pro`, `basic`, `lite`, plus unlisted preview models) are not a quotation basis.

### Result 7: Qwen3-ASR on one H100 NVL reaches 7.09% FLEURS CER and 69 ms P50 with vLLM CUDA Graph

Result files committed on 25–26 June 2026 ([7e9699d5](https://github.com/david-xinyuwei/david-share/commit/7e9699d5e21a931d6183a25c0e840876f6f4e0b0) to [1a13ff68](https://github.com/david-xinyuwei/david-share/commit/1a13ff68d141db43e95c107840297cf8989b4628)), measured on one Azure VM with 1 × H100 NVL 95 GB (VM size not recorded) using public FLEURS `cmn_hans_cn` audio and official Qwen samples ([Qwen3-ASR-Training-Inference-Validation-on-Azure/README.md](Qwen3-ASR-Training-Inference-Validation-on-Azure/README.md)):

<img src="Qwen3-ASR-Training-Inference-Validation-on-Azure/images/solution_architecture.png" width="900" alt="ASR Validation Pipeline, audio in, model, transcript, evaluate, fine-tune, re-evaluate: Audio Files (resample to 16 kHz mono; WAV, FLAC, MP3) go through VAD + Chunking (split long recordings; overlap and stitching), Qwen3-ASR (Transformers or vLLM; 0.6B or 1.7B), Raw Transcript and CER / WER Eval against FLEURS ground truth, and Error Analysis with LoRA / QLoRA SFT (rank 16, fp32; decoder or encoder) feeds back into Qwen3-ASR. Below are three Validation Gates, Quality (CER / WER, hotword recall, DER if labels exist), Serving (RTF, P50/P95, throughput, failure rate) and Training (dataloader profiling, NCCL / checkpoint, quantized stability), and the output, a reproducible baseline pack of metrics JSON, endpoint benchmark JSON, environment facts and an evidence checklist.">

What the figure shows: the loop that Chapter 7 runs, from audio preparation through Qwen3-ASR transcription and CER / WER evaluation to error analysis and LoRA / QLoRA fine-tuning, and the quality, serving and training gates that a result must pass. The figure names no GPU and no measured value; the measured values are in the table below. Author's diagram from [Qwen3-ASR-Training-Inference-Validation-on-Azure/README.md](Qwen3-ASR-Training-Inference-Validation-on-Azure/README.md).

| Validation area | Measured result | Raw evidence |
|---|---|---|
| Public FLEURS CER (200 ZH samples) | `Qwen3-ASR-0.6B`: 7.74% (95/200 perfect); `1.7B`: 7.09% (102/200 perfect) | `results/fleurs_cer_qwen3_asr_0.6b.json`, `1.7b.json` |
| Long audio direct input (`1.7B`) | 30 s: 1.77 s (98 chars); 60 s: 2.04 s (196 chars); 180 s: 82.73 s, collapsed to 16 chars | `results/h100/h100_long_audio_test.json` |
| Fine-tuning (`0.6B`, FP32; BF16 gave `grad_norm=nan`) | Full SFT (100 samples): 21.53% CER on 200 held-out samples (overfit); LoRA rank=16 (0.78% params, 43.3 s): 5.48% CER on 80 samples; QLoRA: 5.69%; Encoder-only: 6.26% | `results/lora_sft_result.json`, `lora_sft_cer.json`, `qlora_sft_result.json` |
| Serving latency (`1.7B`, short clip, 10 runs) | Transformers P50 522 ms; vLLM eager P50 369 ms; vLLM CUDA Graph ON P50 69 ms (~5x over eager, ~7x over Transformers); 20-sample CER 5.90% vs 6.65% (18/20 exact) | `results/cuda_graph_ab.json`, `accuracy_verification.json` |
| Real 8–16 s FLEURS concurrency (vLLM) | c32 sweet spot: 128/128 (100%), P50 395 ms, 74.9 req/s; c128 batch ceiling: 512/512 (100%), P50 4,279 ms, 0.08% CER delta; c256: 89.6% success | `results/supplemental_benchmark.json`, `concurrent_cer_benchmark.json` |
| Dataloader & serving engine boundary | 200 samples total 0.628 s: GPU transfer 0.310 s (49.4%) > decode 0.196 s (31.2%); vLLM supports Qwen3-ASR natively, SGLang v0.5.13 has no registry entry, TensorRT-LLM v1.2.1 lists Whisper only | `results/dataloader_profile.json`, `docs/sglang-trtllm-asr-boundary.md` |

Scope limits: public FLEURS samples prove the harness only and do not represent proprietary audio, hotwords or diarization; Gemma 3n E2B-it requires explicit text prompts and has no full FLEURS CER sweep here; FP8 and multi-GPU `torchrun` training were not completed.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Chapter 1: load the 5,895 training and 381 test rows, resample to 16 kHz and compute log-Mel features | machine `a100vm`, 1 × NVIDIA A100 80GB PCIe | not recorded | VM size not recorded, no price |
| Chapter 1: fine-tune `openai/whisper-medium` for 500 steps, evaluating every 100 steps | machine `a100vm`, 1 × NVIDIA A100 80GB PCIe | 3,014.6 s (50.2 min) | VM size not recorded, no price |
| Chapter 2: cut the 49.2-minute test audio into 11,812 windows and extract their features | machine with CUDA (PyTorch 2.0.1+cu118); GPU model not recorded | 16 s | machine not recorded, no price |
| Chapter 2: train the baseline and the enhanced `SimpleFCN`, 10 epochs each | same machine | 2.63 s and 2.57 s | machine not recorded, no price |
| Chapter 2: score the 11,812 windows three times (baseline test, untrained-model mining, enhanced test) | same machine | 2 s per pass | machine not recorded, no price |
| Chapter 2: PyTorch and ONNX Runtime inference, 1,000 iterations each | same machine | 0.0905 ms and 0.0175 ms per sample; total not recorded | machine not recorded, no price |
| Chapter 3: synthesize dialogue with `VibeVoice-7B` in the Gradio demo | Azure A10 GPU VM and Azure A100 GPU VM | not recorded | VM sizes not recorded, no price |
| Chapter 4: de-identify the Chinese and English test sentences in the Streamlit app | Streamlit app on a VM, with Azure AI Language as the NER backend | not recorded | VM and Azure AI Language prices not recorded |
| Chapter 5: transcribe the 4 AMI clips (282 s of audio) with each of the 6 paths on 2 October 2026 | Azure AI Speech, Azure AI Foundry and Azure OpenAI endpoints, called from one client | whole-file paths: median 6.707 to 7.777 s per clip; streaming paths received the audio at real-time pace; total run time not recorded | Azure AI Speech, MAI-Transcribe-2 and Azure OpenAI prices not recorded |
| Chapter 7: FLEURS CER baseline, 200 samples per model | Azure VM with 1 × NVIDIA H100 NVL 95 GB; VM size and region not recorded | 132.7 s (`0.6B`), 133.0 s (`1.7B`) | VM size not recorded, no price |
| Chapter 7: full-parameter SFT of `0.6B` on 100 samples (FP32, 3 epochs), then CER on 200 samples | same H100 NVL VM | 69.8 s training, 325.0 s CER check | VM size not recorded, no price |
| Chapter 7: LoRA, QLoRA and encoder-only SFT, each followed by an 80-sample CER check | same H100 NVL VM | LoRA 43.3 s + 43.2 s; QLoRA 59.8 s + 88.3 s; encoder-only 28.7 s + 49.2 s | VM size not recorded, no price |
| Chapter 7: BF16 and 4-bit NF4 inference on 80 samples | same H100 NVL VM | 57.6 s and 77.4 s | VM size not recorded, no price |
| Chapter 7: 30 s, 60 s and 180 s audio sent directly to `1.7B` | same H100 NVL VM | 1.769 s, 2.044 s and 82.726 s | VM size not recorded, no price |
| Chapter 7: 20-sample accuracy check, Transformers against vLLM | same H100 NVL VM | 12.0 s (Transformers), 2.0 s (vLLM CUDA Graph ON), 8.3 s (CUDA Graph OFF) | VM size not recorded, no price |
| Chapter 7: concurrency sweeps from c16 to c256 on 8–16 s audio | same H100 NVL VM | not recorded | VM size not recorded, no price |
| Chapter 7: collect the training environment | Azure VM `a10gpuvm` in Canada Central, and the WSL2 host `winvm2` | not recorded | VM size not recorded, no price |
| Step 1: the hub's offline tests | your machine | under 1 second (17 tests in 0.230 s, 9 December 2026) | no Azure charge |

Where these come from: Chapter 1 from `train_runtime` in cell 18 of [STT-SFT/code.ipynb](STT-SFT/code.ipynb) and the `nvidia-smi` screenshot [STT-SFT/images/wx-30ac7cfb1ded.webp](STT-SFT/images/wx-30ac7cfb1ded.webp) (host `a100vm`, 5 October 2024); Chapter 2 from the timers and progress bars saved in [voice-wake-word/Wake_Word_Hard_Negative_Mining.ipynb](voice-wake-word/Wake_Word_Hard_Negative_Mining.ipynb); Chapters 3 and 4 from the chapter READMEs in [VibeVoice-TTS/](VibeVoice-TTS/) and [Chinese-PII-With-Azure-Speech-Service/](Chinese-PII-With-Azure-Speech-Service/); Chapter 5 from [Meeting-Transcription-AMI-English/README.md](Meeting-Transcription-AMI-English/README.md) and [scores.md](Meeting-Transcription-AMI-English/scores.md); Chapter 7 from the `elapsed_s`, `runtime_s`, `train_runtime_s`, `transcribe_seconds`, `time_s` and `gpu` fields of [fleurs_cer_qwen3_asr_0.6b.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/fleurs_cer_qwen3_asr_0.6b.json), [fleurs_cer_qwen3_asr_1.7b.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/fleurs_cer_qwen3_asr_1.7b.json), [sft_v3_log_summary.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/sft_v3_log_summary.json), [fleurs_cer_finetuned_fp32.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/fleurs_cer_finetuned_fp32.json), [lora_sft_result.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/lora_sft_result.json), [qlora_sft_result.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/qlora_sft_result.json), [encoder_only_sft_result.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/encoder_only_sft_result.json), [qwen3_asr_0.6b_4bit_cer_comparison.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/qwen3_asr_0.6b_4bit_cer_comparison.json), [h100_long_audio_test.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/h100/h100_long_audio_test.json) and [accuracy_verification.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/accuracy_verification.json), and the host name in [training_env_a10vm.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/training_env_a10vm.json). No row has both a measured time and a recorded VM size: the Chapter 7 run files record the GPU but not the VM size, and `Standard_NC40ads_H100_v5` appears in the Chapter 7 README only as a recommended size. So no cost is computed from the Azure Retail Prices API (Linux pay-as-you-go list prices, read 8 December 2026). The figures leave out storage, network, idle VM time, model and dataset downloads, and the usage charges of Azure AI Speech, Azure OpenAI and Azure AI Language. Chapter 6 compiles documentation and records no run, so it has no row.

## Steps

Check out this hub to run the offline checks immediately, then enter whichever chapter matches your workload.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | sparse-checkout this hub and run the 17 offline checks | `git sparse-checkout set Multimodal-Models/Speech-Models-on-Azure` then `python -m unittest discover -s tests -v` | seconds |
| 2 | your machine (optional) | pull Git LFS audio/JSON/PDF binaries for Chapters 3 and 5 | `git lfs pull --include "Multimodal-Models/Speech-Models-on-Azure/**"` | not recorded |
| 3 | your machine (optional) | run Chapter 7's stdlib ASR metric and mock-endpoint harness | `cd Qwen3-ASR-Training-Inference-Validation-on-Azure && python scripts/run_harness_tests.py` | seconds |
| 4 | your machine (optional) | inspect Chapter 5 AMI scores/transcripts and Chapter 6 Voice Live offline reference | open `Meeting-Transcription-AMI-English/scores.md` and `Azure-Voice-Live/azure-voice-live-components.html` | seconds |
| 5 | local or Azure GPU VM (optional) | run a live chapter workload (Chapters 1, 2, 3, 4 or 7) | see chapter commands below and each chapter's README | 2.6 s to 50 min (recorded runs) |

Prerequisites:

- **Offline checks (Steps 1, 3 and 4).** Git and Python 3.10+ standard library only. No GPU, Azure account, network API or third-party package is needed.
- **Git LFS (Step 2).** Required only for the binary `.wav` clips, `manifest.json` and `scores.json` in Chapter 5 and `2508.19205v1.pdf` in Chapter 3.
- **Live GPU workloads (Chapters 1, 2, 3 and 7).** Chapter 1 recommends a 24 GB+ VRAM GPU; Chapter 2 runs on CPU or CUDA (`torch>=2.0.0`); Chapter 3 `VibeVoice-7B` needs about 20 GB VRAM (tested on Azure A10 and A100); Chapter 7 was measured on an Azure VM with 1 × H100 NVL 95 GB (VM size not recorded; [its README](Qwen3-ASR-Training-Inference-Validation-on-Azure/README.md) recommends `NC40ads H100 v5` for a single-model serving PoC) with Python 3.11 for `qwen-asr[vllm]`.
- **Azure services and accounts (Chapters 1, 4, 5 and 6).** Chapter 1 uses Hugging Face and Weights & Biases accounts; Chapter 4 needs an Azure AI Language key and endpoint (`TA_KEY`, `TA_ENDPOINT`); Chapters 5 and 6 target Azure AI Foundry, Azure AI Speech and Azure OpenAI endpoints.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/Speech-Models-on-Azure
cd Multimodal-Models/Speech-Models-on-Azure

python -m unittest discover -s tests -v
```

The last command needs no Azure access or GPU and ends with:

```text
Ran 17 tests in <n>s

OK
```

### 2. Pull Git LFS binaries (optional)

```powershell
git lfs pull --include "Multimodal-Models/Speech-Models-on-Azure/**"
```

Expected result: the 4 AMI `.wav` clips, `manifest.json`, `scores.json` and `VibeVoice-TTS/2508.19205v1.pdf` replace their ~130-byte LFS pointer text with binary payloads.

### 3. Run Chapter 7's local harness or enter a live chapter

```bash
# Chapter 7: zero-dependency local harness (mock HTTP server + WER/CER tests)
cd Qwen3-ASR-Training-Inference-Validation-on-Azure
python3 scripts/run_harness_tests.py

# Chapter 7: vLLM serving on an Azure H100 VM (in a clean Python 3.11 env with qwen-asr[vllm])
qwen-asr-serve Qwen/Qwen3-ASR-1.7B --gpu-memory-utilization 0.8 --host 0.0.0.0 --port 8000

# Chapter 4: Presidio + Azure AI Language Streamlit app (set TA_KEY and TA_ENDPOINT)
cd ../Chinese-PII-With-Azure-Speech-Service/code
streamlit run --server.address 0.0.0.0 presidio_streamlit.py

# Chapter 3: VibeVoice-7B Gradio demo on an Azure A10/A100 VM (after installing VibeVoice)
python demo/gradio_demo.py --model_path vibevoice/VibeVoice-7B --share
```

Expected vLLM startup output recorded in Chapter 7:

```text
INFO: Supported tasks: ['generate', 'transcription']
INFO: Encoder cache initialized with budget of 8192 tokens
INFO: Started server process [PID]
INFO: Uvicorn running on http://0.0.0.0:8000
```

For Chapters 1 and 2, install each chapter's `requirements.txt` and run `STT-SFT/code.ipynb` or `voice-wake-word/Wake_Word_Hard_Negative_Mining.ipynb` in Jupyter.

### If a step stops

| You see | Do |
|---|---|
| `version https://git-lfs.github.com/spec/v1` inside AMI `.wav` / `scores.json` or `2508.19205v1.pdf` | run `git lfs pull --include "Multimodal-Models/Speech-Models-on-Azure/**"`; without LFS, read plain-text [Meeting-Transcription-AMI-English/scores.md](Meeting-Transcription-AMI-English/scores.md) |
| `RuntimeError: Please fill in the Text Analytics endpoint details` (Chapter 4) | set `TA_KEY` and `TA_ENDPOINT` or enter your Azure AI Language key and endpoint in the Streamlit sidebar |
| `ValueError: Model family <name> not supported` (Chapter 4) | select a configured backend in `presidio_streamlit.py` (`Azure AI Language`, `spaCy`, `Flair`, `HuggingFace`, `stanza`) |
| `Hard negatives not found` or missing `.npy` / `.wav` files (Chapter 2) | follow [voice-wake-word/DATA_REQUIREMENTS.md](voice-wake-word/DATA_REQUIREMENTS.md) to supply positive/negative `.npy` arrays and a 16 kHz mono test WAV |
| `grad_norm=nan` from step 1 during Qwen3-ASR SFT (Chapter 7) | switch training to FP32 (`bf16=False, fp16=False, dtype=torch.float32`); Qwen3-ASR's audio encoder produces NaN under BF16 training |
| Missing `vllm.inputs.data` or `ERROR: vLLM CUDA Graph server failed to start` (Chapter 7) | create a clean Python 3.11 conda/venv environment and install `pip install qwen-asr[vllm]` so package versions match |
| `ConnectError('[Errno 24] Too many open files')` at concurrency 256 (Chapter 7) | raise the open-file descriptor limit (`ulimit -n`) and size interactive traffic to the tested c16–c32 band (c128 max for batch) |
| Long audio (180 s) collapses to a few characters (Chapter 7) | split long recordings with VAD into ~30 s chunks with 1–2 s overlap and stitch transcripts instead of sending one long file |
| Gemma 3n fails in SDPA/cuDNN on `head_dim=256` (Chapter 7) | pass `attn_implementation="eager"` or use PyTorch 2.6+ with cuDNN 9.1+ as documented in [gemma-3n-audio-feasibility.md](Qwen3-ASR-Training-Inference-Validation-on-Azure/docs/gemma-3n-audio-feasibility.md) |

