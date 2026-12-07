# Sora on Azure: Generate and Remix Videos with Sora-2, and How Sora Works

[![Area: Multimodal Models](https://img.shields.io/badge/Area-Multimodal%20Models-0078D4)](../README.MD) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README-CN.md)

## Purpose

This folder answers two questions, one page each:

1. How do you create a video with `sora-2` on Azure OpenAI, wait for it, download it and remix it? [azure-api/](azure-api/README.md) has a small Python client, [`sora_client.py`](azure-api/sora_client.py), that calls the v1 video endpoints (`POST /videos`, `GET /videos/{id}`, `GET /videos/{id}/content`, `POST /videos/{id}/remix`), and an interactive demo, [`demo.py`](azure-api/demo.py).
2. How does Sora generate video? [theory/](theory/readme.md) explains, in Chinese, the main approaches to text-to-video, how Sora is trained and how it generates, why it works on patches, how it keeps long videos consistent at variable resolution, and how a diffusion transformer (DiT) differs from ViT.

## Steps

1. Deploy `sora-2` in an Azure OpenAI resource and note its key and the base URL `https://<your-resource>.openai.azure.com/openai/v1`.
2. Install and run the demo:

   ```bash
   cd azure-api
   pip install -r requirements.txt
   python demo.py
   ```

   The demo asks for the key, the base URL, a prompt and a length of 4, 8 or 12 seconds. It creates the video, waits for it, downloads it, then makes a remix of the same video and prints the names of both files.
3. To call the endpoints from your own code, use `SoraVideoClient` in `sora_client.py`; [azure-api/README.md](azure-api/README.md) lists the parameters of each call.
