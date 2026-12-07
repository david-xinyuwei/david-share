# Azure 上的 Sora：用 Sora-2 生成和改编视频，以及 Sora 的工作原理

[![Area: Multimodal Models](https://img.shields.io/badge/Area-Multimodal%20Models-0078D4)](../README.MD) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](README.md) | **中文**

## 目的

本目录回答两个问题，各有一页：

1. 在 Azure OpenAI 上怎么用 `sora-2` 生成视频、等待完成、下载，再对它做改编（remix）？[azure-api/](azure-api/README.md) 里有一个小型 Python 客户端 [`sora_client.py`](azure-api/sora_client.py)，调用 v1 视频接口（`POST /videos`、`GET /videos/{id}`、`GET /videos/{id}/content`、`POST /videos/{id}/remix`），以及一个交互式演示 [`demo.py`](azure-api/demo.py)。
2. Sora 是怎么生成视频的？[theory/](theory/readme.md) 用中文讲解文生视频的主要技术路线、Sora 的训练与生成过程、为什么要切成 patch、长视频如何保持一致并支持可变分辨率，以及扩散 Transformer（DiT）与 ViT 的区别。

## 操作步骤

1. 在 Azure OpenAI 资源里部署 `sora-2`，记下密钥和 base URL `https://<your-resource>.openai.azure.com/openai/v1`。
2. 安装并运行演示：

   ```bash
   cd azure-api
   pip install -r requirements.txt
   python demo.py
   ```

   演示程序会依次询问密钥、base URL、提示词和视频时长（4、8 或 12 秒），生成视频、等待完成并下载，再对同一视频做一次改编，最后打印两个文件的文件名。
3. 在自己的代码里调用时，使用 `sora_client.py` 中的 `SoraVideoClient`；各接口的参数见 [azure-api/README.md](azure-api/README.md)。
