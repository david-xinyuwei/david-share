# 第 7 章 语言模型小型化及在边缘端的部署

[![Area: Code of Book](https://img.shields.io/badge/Area-Code%20of%20Book-0078D4)](../README.md) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](README.md) | **中文**

## 目的

《[大语言模型原理、训练及应用——基于GPT](../README_CN.md)》第 7 章“语言模型小型化及在边缘端的部署”的配套 notebook 和演示视频。

| 文件 | 内容 |
|---|---|
| [`optimize-llama-2-gptq.ipynb`](optimize-llama-2-gptq.ipynb) | 用 Hugging Face Optimum 和 AutoGPTQ 对 `philschmid/llama-2-7b-instruction-generator` 做 4 bit GPTQ 训练后量化 |
| [`osschat-successfully.ipynb`](osschat-successfully.ipynb) | 用开源模型搭的 Gradio 语音对话应用：Whisper large-v2 做语音识别，本地 OpenAI 兼容服务 `http://localhost:8000/v1` 后面的 `mistral` 模型做对话，Bark 做语音合成。notebook 里保存的输出显示应用在 7860 端口运行并生成了临时公网链接，之后被键盘中断停止 |
| [`OLMchat.mp4`](OLMchat.mp4) | 演示视频，2.2 MB，存放在 Git LFS |
| [`requirements.txt`](requirements.txt) | 两个 notebook 用到的 Python 包 |

## 操作步骤

1. 准备一台带 NVIDIA GPU 的机器。
2. GPTQ notebook：第一个代码单元格会安装它编写时用的版本（`transformers==4.32.1`、`optimum==1.12.0`、`auto-gptq==0.4.2`、`accelerate==0.22.0`），请在单独的环境中运行。
3. 对话 notebook：先在 8000 端口启动一个提供 Mistral 模型的 OpenAI 兼容服务（例如用 vLLM），运行 `pip install -r requirements.txt`，再运行 notebook。
