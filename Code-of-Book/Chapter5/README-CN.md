# 第 5 章 GPT应用开发实践

[![Area: Code of Book](https://img.shields.io/badge/Area-Code%20of%20Book-0078D4)](../README.md) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](README.md) | **中文**

## 目的

《[大语言模型原理、训练及应用——基于GPT](../README_CN.md)》第 5 章“GPT应用开发实践”的配套 notebook。目录名就是书中的小节编号。

| 文件 | 内容 |
|---|---|
| [`5.2.4-RAG-Example/doc/rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb) | 5.2.4 节：基于 Azure OpenAI，用 LangChain 对 PDF 和 Word 文件做 RAG，并用 Ragas 给回答打分。示例文档是介绍故宫的 [`故宫简介.pdf`](5.2.4-RAG-Example/doc/%E6%95%85%E5%AE%AB%E7%AE%80%E4%BB%8B.pdf)，存放在 Git LFS |
| [`5.2.4-RAG-Example/doc/.env.example`](5.2.4-RAG-Example/doc/.env.example) | RAG notebook 读取的 6 项配置：Azure OpenAI 密钥、API 版本、endpoint、对话模型部署名、向量模型部署名和向量模型名 |
| [`5.3.2-Listing-Example/listing.ipynb`](5.3.2-Listing-Example/listing.ipynb) | 5.3.2 节：用 Azure OpenAI chat completions（API 版本 `2024-02-15-preview`）改写亚马逊商品 listing 的标题和卖点条目 |
| [`requirements.txt`](requirements.txt) | 两个 notebook 用到的 Python 包 |

## 操作步骤

1. 运行 `pip install -r requirements.txt`。
2. RAG notebook：在 `5.2.4-RAG-Example/doc/` 里把 `.env.example` 复制为 `.env` 并填入自己的值，在这个目录下运行 notebook。它用的是 LangChain 早期的导入路径（`langchain.chat_models`、`langchain.document_loaders`、`langchain.vectorstores`）；现在的 LangChain 版本把这些类放在 `langchain_community` 和 `langchain_openai` 中。
3. Listing notebook：在它旁边新建 `azure.env`，写入 `OPENAI_API_BASE`（Azure OpenAI endpoint）、`OPENAI_API_KEY` 和 `AZURE_OPENAI_DEPLOYMENT`，然后运行。
4. 两个 notebook 都没有保存运行输出。
