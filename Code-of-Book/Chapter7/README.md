# Chapter 7: Small Language Models and Edge Deployment

[![Area: Code of Book](https://img.shields.io/badge/Area-Code%20of%20Book-0078D4)](../README.md) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README-CN.md)

## Purpose

Companion notebooks and a demo video for chapter 7, *Small language models and edge deployment* (语言模型小型化及在边缘端的部署), of the book [*The Principles, Training and Applications of Large Language Models — Based on GPT*](../README.md).

| File | What it is |
|---|---|
| [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) | 4-bit GPTQ post-training quantization of `philschmid/llama-2-7b-instruction-generator` with Hugging Face Optimum and AutoGPTQ |
| [`osschat-successfully.ipynb`](osschat-successfully.ipynb) | A Gradio voice chat app built from open models: Whisper large-v2 for speech recognition, a `mistral` model behind a local OpenAI-compatible server at `http://localhost:8000/v1`, and Bark for speech output. Its saved output shows the app serving on port 7860 with a temporary public link, then stopped from the keyboard |
| [`OLMchat.mp4`](OLMchat.mp4) | Demo video, 2.2 MB, stored with Git LFS |
| [`requirements.txt`](requirements.txt) | Python packages for both notebooks |

## Steps

1. Use a machine with an NVIDIA GPU.
2. GPTQ notebook: its first code cell installs the versions it was written for (`transformers==4.32.1`, `optimum==1.12.0`, `auto-gptq==0.4.2`, `accelerate==0.22.0`); run it in its own environment.
3. Chat notebook: start an OpenAI-compatible server for a Mistral model on port 8000 (for example with vLLM), run `pip install -r requirements.txt`, then run the notebook.
