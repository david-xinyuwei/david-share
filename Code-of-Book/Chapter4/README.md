# Chapter 4: Optimizing and Orchestrating GPT

[![Area: Code of Book](https://img.shields.io/badge/Area-Code%20of%20Book-0078D4)](../README.md) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README-CN.md)

## Purpose

Companion files for chapter 4, *Optimizing and orchestrating GPT* (GPT的优化与编排), of the book [*The Principles, Training and Applications of Large Language Models — Based on GPT*](../README.md): a retrieval-augmented generation (RAG) notebook that runs on one machine, chat-format fine-tuning data, and two PDF source documents.

| File | What it is |
|---|---|
| [`phi2rag.ipynb`](phi2rag.ipynb) | RAG with a small model served by Ollama (the model is set in `OLLAMA_MODEL`), LlamaIndex, `BAAI/bge-small-en-v1.5` embeddings and a Chroma vector store. Adapted from a Kaggle notebook by Korkrid Akepanidtaworn, who is credited at its top |
| [`training.jsonl`](training.jsonl), [`validation.jsonl`](validation.jsonl) | 65 training and 15 validation examples in the chat format (`system`, `user` and `assistant` messages) that Azure OpenAI fine-tuning accepts |
| [`2401.08500.pdf`](2401.08500.pdf), [`4 days Beijing City Highlights Tour.pdf`](4%20days%20Beijing%20City%20Highlights%20Tour.pdf) | Source documents: arXiv paper 2401.08500 and a four-day Beijing tour itinerary, stored with Git LFS |
| [`requirements.txt`](requirements.txt) | Python packages for the notebook |

## Steps

1. Install [Ollama](https://ollama.com), pull the model you set in `OLLAMA_MODEL`, and keep the Ollama server running on port 11434.
2. Run `pip install -r requirements.txt`, then the notebook. Its saved outputs show the chat requests to `http://localhost:11434/api/chat` returning HTTP 200.
3. To fine-tune, upload `training.jsonl` and `validation.jsonl` as the training and validation files of an Azure OpenAI fine-tuning job.
