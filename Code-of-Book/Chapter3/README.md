# Chapter 3: GPU Pooling, the Compute Foundation for Large Language Models

[![Area: Code of Book](https://img.shields.io/badge/Area-Code%20of%20Book-0078D4)](../README.md) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README-CN.md)

## Purpose

Companion notebook for chapter 3, *GPU pooling: building the compute foundation for large language models* (GPU池化——构建大语言模型算力基础), of the book [*The Principles, Training and Applications of Large Language Models — Based on GPT*](../README.md).

| File | What it is |
|---|---|
| [`Text_Classification_Sentiment_Analysis.ipynb`](Text_Classification_Sentiment_Analysis.ipynb) | NVIDIA NeMo tutorial: sentiment analysis as text classification on the Stanford Sentiment Treebank (SST-2). It fine-tunes `bert-base-uncased` with PyTorch Lightning and runs the exported model with ONNX Runtime |
| [`requirements.txt`](requirements.txt) | The packages the notebook imports, apart from NeMo |

## Steps

1. Use a machine with an NVIDIA GPU and CUDA, and run `pip install -r requirements.txt`.
2. Open the notebook and run the cells in order. Its first cells install NeMo from the NeMo Git branch set in the `BRANCH` variable and download SST-2; keep that branch so that the NeMo imports match.
3. The notebook keeps no saved outputs.
