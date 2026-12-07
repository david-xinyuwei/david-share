# 第 4 章 GPT的优化与编排

[![Area: Code of Book](https://img.shields.io/badge/Area-Code%20of%20Book-0078D4)](../README.md) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](README.md) | **中文**

## 目的

《[大语言模型原理、训练及应用——基于GPT](../README_CN.md)》第 4 章“GPT的优化与编排”的配套文件：一个在单机上运行的检索增强生成（RAG）notebook、对话格式的微调数据，以及两份 PDF 源文档。

| 文件 | 内容 |
|---|---|
| [`phi2rag.ipynb`](phi2rag.ipynb) | 用 Ollama 提供的小模型（模型在 `OLLAMA_MODEL` 中指定）、LlamaIndex、`BAAI/bge-small-en-v1.5` 向量模型和 Chroma 向量库实现 RAG。改编自 Korkrid Akepanidtaworn 的 Kaggle notebook，notebook 开头注明了原作者 |
| [`training.jsonl`](training.jsonl)、[`validation.jsonl`](validation.jsonl) | 65 条训练样本和 15 条验证样本，采用 Azure OpenAI 微调接受的对话格式（`system`、`user`、`assistant` 三类消息） |
| [`2401.08500.pdf`](2401.08500.pdf)、[`4 days Beijing City Highlights Tour.pdf`](4%20days%20Beijing%20City%20Highlights%20Tour.pdf) | 源文档：arXiv 论文 2401.08500 和一份北京四日游行程，存放在 Git LFS |
| [`requirements.txt`](requirements.txt) | notebook 用到的 Python 包 |

## 操作步骤

1. 安装 [Ollama](https://ollama.com)，拉取 `OLLAMA_MODEL` 中指定的模型，让 Ollama 服务在 11434 端口保持运行。
2. 运行 `pip install -r requirements.txt`，再运行 notebook。notebook 里保存的输出显示，发往 `http://localhost:11434/api/chat` 的对话请求都返回了 HTTP 200。
3. 如需微调，把 `training.jsonl` 和 `validation.jsonl` 分别作为 Azure OpenAI 微调任务的训练文件和验证文件上传。
