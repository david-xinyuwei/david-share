# Chapter 5: Building GPT Applications

[![Area: Code of Book](https://img.shields.io/badge/Area-Code%20of%20Book-0078D4)](../README.md) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README-CN.md)

## Purpose

Companion notebooks for chapter 5, *Building GPT applications* (GPT应用开发实践), of the book [*The Principles, Training and Applications of Large Language Models — Based on GPT*](../README.md). The folder names are the book's section numbers.

| File | What it is |
|---|---|
| [`5.2.4-RAG-Example/doc/rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb) | Section 5.2.4: RAG over PDF and Word files with LangChain on Azure OpenAI, with the answers scored by Ragas. The sample document is [`故宫简介.pdf`](5.2.4-RAG-Example/doc/%E6%95%85%E5%AE%AB%E7%AE%80%E4%BB%8B.pdf), an introduction to the Palace Museum, stored with Git LFS |
| [`5.2.4-RAG-Example/doc/.env.example`](5.2.4-RAG-Example/doc/.env.example) | The six settings the RAG notebook reads: Azure OpenAI key, API version, endpoint, chat deployment, embedding deployment and embedding model |
| [`5.3.2-Listing-Example/listing.ipynb`](5.3.2-Listing-Example/listing.ipynb) | Section 5.3.2: rewrites the title and bullet points of an Amazon product listing with Azure OpenAI chat completions (API version `2024-02-15-preview`) |
| [`requirements.txt`](requirements.txt) | Python packages for both notebooks |

## Steps

1. Run `pip install -r requirements.txt`.
2. RAG notebook: in `5.2.4-RAG-Example/doc/`, copy `.env.example` to `.env`, fill in your values, and run the notebook from that folder. It uses LangChain's early import paths (`langchain.chat_models`, `langchain.document_loaders`, `langchain.vectorstores`); current LangChain releases provide these classes in `langchain_community` and `langchain_openai`.
3. Listing notebook: create `azure.env` next to it with `OPENAI_API_BASE` (your Azure OpenAI endpoint), `OPENAI_API_KEY` and `AZURE_OPENAI_DEPLOYMENT`, then run it.
4. Neither notebook keeps saved outputs.
