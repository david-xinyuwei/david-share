# The Principles, Training and Applications of Large Language Models — Based on GPT: Companion Files

[![Book: China Machine Press, 2024](https://img.shields.io/badge/Book-China%20Machine%20Press%202024-0078D4)](https://book.douban.com/subject/37196036/) ![ISBN 978-7-111-76235-5](https://img.shields.io/badge/ISBN-978--7--111--76235--5-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../LICENSE)

> **Book**: 大语言模型原理、训练及应用——基于GPT, by Xinyu Wei (魏新宇), Xuebing Bai (白雪冰) and Boyang Zhou (周博洋). China Machine Press (机械工业出版社), September 2024, 272 pages.

**English** | [中文](README_CN.md)

<img src="../IMAGES/5.png" alt="Book cover" width="250">

## Purpose

The book has seven chapters. This folder holds the notebooks, sample data and demo videos for six of them; chapter 2 has no companion files. Each chapter folder's README lists its files and how to run them.

| Chapter | Title in the book | Folder | What the folder holds |
|---|---|---|---|
| 1 | Understanding large language models (认识大语言模型) | [Chapter1](Chapter1/) | A GPT-4V demonstration video |
| 2 | Training large language models (大语言模型训练) | — | No companion files |
| 3 | GPU pooling: building the compute foundation for large language models (GPU池化——构建大语言模型算力基础) | [Chapter3](Chapter3/) | NVIDIA NeMo sentiment-analysis notebook: BERT fine-tuned on SST-2, then run with ONNX Runtime |
| 4 | Optimizing and orchestrating GPT (GPT的优化与编排) | [Chapter4](Chapter4/) | RAG on one machine with Ollama, LlamaIndex and Chroma; chat-format fine-tuning data; two PDF source documents |
| 5 | Building GPT applications (GPT应用开发实践) | [Chapter5](Chapter5/) | Section 5.2.4: RAG with LangChain and Ragas on Azure OpenAI; section 5.3.2: rewriting an Amazon product listing with Azure OpenAI |
| 6 | Building Copilot applications (Copilot应用开发实践) | [Chapter6](Chapter6/) | BikeBee sample Word document and presentation |
| 7 | Small language models and edge deployment (语言模型小型化及在边缘端的部署) | [Chapter7](Chapter7/) | 4-bit GPTQ quantization of a Llama 2 7B model; a voice chat app built from open models; a demo video |

Before you start:

1. Videos (`.mp4`), PDFs and the Office files are stored with Git LFS. A file of about 130 bytes is the LFS pointer, not the file.
2. The notebooks were written for the 2024 book, and the libraries they use have changed since. Each chapter README names the versions or import paths to use.
3. Notebooks that call Azure OpenAI read the endpoint and key from an environment file you create. No keys are stored in this folder.

The chapter titles come from the publisher's description of the book on [Douban](https://book.douban.com/subject/37196036/).

## Steps

1. Get only this folder and its LFS files:

   ```bash
   git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
   cd david-share
   git sparse-checkout set Code-of-Book
   git lfs pull --include "Code-of-Book/**"
   ```

   Expected: `Code-of-Book/Chapter1/GPT-4V视频.mp4` is 1.6 MB.
2. Open a chapter folder and follow its README.

