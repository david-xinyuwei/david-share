# Speech Models on Azure: Whisper Fine-Tuning, Wake Words, Long-Form Speech, PII in Transcripts, Meeting Transcription and Voice Live Components

[![Area: Multimodal Models](https://img.shields.io/badge/Area-Multimodal%20Models-0078D4)](../README.MD) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README_CN.md)

## Purpose

Seven speech projects, one chapter each:

1. How do you fine-tune Whisper speech-to-text for a domain vocabulary such as medicine? See [STT-SFT](STT-SFT/).
2. How do you train a wake-word detector that does not fire on similar-sounding words? See [voice-wake-word](voice-wake-word/), which uses hard negative mining.
3. What does Microsoft VibeVoice produce for long, multi-speaker speech, and how is it run? See [VibeVoice-TTS](VibeVoice-TTS/).
4. How do you find and mask Chinese personal data in speech transcripts with Microsoft Presidio and Azure AI Language? See [Chinese-PII-With-Azure-Speech-Service](Chinese-PII-With-Azure-Speech-Service/).
5. Which Azure speech path transcribes far-field English meetings with the fewest errors, and how fast does it stream? [Meeting-Transcription-AMI-English](Meeting-Transcription-AMI-English/) measures six paths on four AMI meeting clips: word error rate and streaming latency.
6. Which speech recognition, model and voice components can Azure Voice Live use, and which exact API value does each take in JSON? See [Azure-Voice-Live](Azure-Voice-Live/).
7. How do you validate an open-weight ASR route (Qwen3-ASR) end to end on Azure GPU VMs — FLEURS CER baseline, long-audio chunking, fine-tuning strategy, and vLLM/SGLang/TensorRT-LLM serving? See [Qwen3-ASR-Training-Inference-Validation-on-Azure](Qwen3-ASR-Training-Inference-Validation-on-Azure/).

Each chapter was a standalone project until 7 December 2026 and was moved here with its files unchanged. Models, library versions and results in a chapter are those of the date it was written.

Voice agents built on the Voice Live API are listed under [AI Agents: voice agents](../../Agents/README.md#voice-agents).
