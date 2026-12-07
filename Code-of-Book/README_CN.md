# 《大语言模型原理、训练及应用——基于GPT》配套文件

[![Book: China Machine Press, 2024](https://img.shields.io/badge/Book-China%20Machine%20Press%202024-0078D4)](https://book.douban.com/subject/37196036/) ![ISBN 978-7-111-76235-5](https://img.shields.io/badge/ISBN-978--7--111--76235--5-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../LICENSE)

> **图书**：《大语言模型原理、训练及应用——基于GPT》，魏新宇、白雪冰、周博洋编著，机械工业出版社，2024 年 9 月，272 页。

[English](README.md) | **中文**

<img src="../IMAGES/5.png" alt="封面" width="250">

## 目的

全书共 7 章。本目录收录其中 6 章用到的 notebook、样例数据和演示视频；第 2 章没有配套文件。每章目录的 README 列出该章的文件和运行方法。

| 章 | 书中章名 | 目录 | 目录里有什么 |
|---|---|---|---|
| 1 | 认识大语言模型 | [Chapter1](Chapter1/) | GPT-4V 演示视频 |
| 2 | 大语言模型训练 | — | 没有配套文件 |
| 3 | GPU池化——构建大语言模型算力基础 | [Chapter3](Chapter3/) | NVIDIA NeMo 情感分析 notebook：在 SST-2 上微调 BERT，再用 ONNX Runtime 运行 |
| 4 | GPT的优化与编排 | [Chapter4](Chapter4/) | 用 Ollama、LlamaIndex 和 Chroma 在一台机器上跑的 RAG；对话格式的微调数据；两份 PDF 源文档 |
| 5 | GPT应用开发实践 | [Chapter5](Chapter5/) | 5.2.4 节：基于 Azure OpenAI，用 LangChain 做 RAG、用 Ragas 评估；5.3.2 节：用 Azure OpenAI 改写亚马逊商品 listing |
| 6 | Copilot应用开发实践 | [Chapter6](Chapter6/) | BikeBee 示例 Word 文档和演示文稿 |
| 7 | 语言模型小型化及在边缘端的部署 | [Chapter7](Chapter7/) | Llama 2 7B 模型的 4 bit GPTQ 量化；用开源模型搭的语音对话应用；演示视频 |

开始前需要知道：

1. 视频（`.mp4`）、PDF 和 Office 文件存放在 Git LFS 中。只有 130 字节左右的文件是 LFS 指针，不是文件本身。
2. 这些 notebook 是为 2024 年出版的这本书写的，之后用到的库有过变化。各章 README 写明了要用的版本或要改的导入路径。
3. 调用 Azure OpenAI 的 notebook 从你自己创建的环境变量文件读取 endpoint 和密钥，本目录不保存任何密钥。

章名取自出版方在[豆瓣](https://book.douban.com/subject/37196036/)上的图书简介。

## 操作步骤

1. 只取本目录及其 LFS 文件：

   ```bash
   git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
   cd david-share
   git sparse-checkout set Code-of-Book
   git lfs pull --include "Code-of-Book/**"
   ```

   预期：`Code-of-Book/Chapter1/GPT-4V视频.mp4` 为 1.6 MB。
2. 打开对应章节目录，按该目录的 README 操作。
