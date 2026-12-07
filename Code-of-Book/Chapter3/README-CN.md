# 第 3 章 GPU池化——构建大语言模型算力基础

[![Area: Code of Book](https://img.shields.io/badge/Area-Code%20of%20Book-0078D4)](../README.md) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](README.md) | **中文**

## 目的

《[大语言模型原理、训练及应用——基于GPT](../README_CN.md)》第 3 章“GPU池化——构建大语言模型算力基础”的配套 notebook。

| 文件 | 内容 |
|---|---|
| [`Text_Classification_Sentiment_Analysis.ipynb`](Text_Classification_Sentiment_Analysis.ipynb) | NVIDIA NeMo 教程：把情感分析当作文本分类，在 Stanford Sentiment Treebank（SST-2）上用 PyTorch Lightning 微调 `bert-base-uncased`，再用 ONNX Runtime 运行导出的模型 |
| [`requirements.txt`](requirements.txt) | notebook 用到的 Python 包（NeMo 除外） |

## 操作步骤

1. 准备一台带 NVIDIA GPU 和 CUDA 的机器，运行 `pip install -r requirements.txt`。
2. 打开 notebook 按顺序运行。前几个单元格会按 `BRANCH` 变量指定的 NeMo Git 分支安装 NeMo 并下载 SST-2；保留这个分支，NeMo 的导入路径才对得上。
3. 这个 notebook 没有保存运行输出。
