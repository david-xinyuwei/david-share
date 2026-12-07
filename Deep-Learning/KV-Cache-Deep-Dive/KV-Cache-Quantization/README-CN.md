# KV-Cache 量化

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](README.MD) | **中文**

推理所需的显存主要有三部分：加载的模型、激活值和 KV-cache。

通常情况下，激活值在推理时逐层依次传递，占用的显存并不大。

至于 KV-cache，它的大小会随上下文序列变长、batch size 变大而迅速增长。在 RAG 这类处理长上下文的系统中，这一点尤其突出。

参考链接：https://kaitchup.substack.com/p/kv-cache-quantization-for-memory

##  支持的模型
目前支持 KV cache 的模型如下：

- Llama

- Gemma

- RecurrentGemma

- StableLM

- DBRX

- 采用 Cohere 架构的 LLM

- OLMo

##  测试结果
Hugging Face Transformers 支持 KV cache 量化： pip install git+https://github.com/huggingface/transformers

它同时支持 HQQ 量化和 Quanto。HQQ 比 Quanto 更准确，但效率不如 Quanto；Hugging Face 的报告还指出，HQQ 比 Quanto 慢得多。

我做了一些验证：只用单个 prompt 推理、输出 token 很少时，量化 KV-cache 省不了多少显存；但同时为很多 prompt 生成输出时（200 个 prompt），量化 KV-cache 就能节省大量显存。当然，量化后的 KV-cache 也会在一定程度上降低推理速度。

测试结果如下：

![图片](images/5.png)

### 使用 HQQ 量化 KV-cache
分词和模型生成之前：

已分配显存：5.31 GB
已预留显存：5.40 GB

分词之后：

已分配显存：5.31 GB
已预留显存：5.40 GB

模型生成之后：

已分配显存：5.32 GB
已预留显存：29.34 GB

![图片](images/1.HQQ%20.png)
### 使用 quanto 量化 KV-cache

分词和模型生成之前：

已分配显存：5.31 GB
已预留显存：5.40 GB

分词之后：

已分配显存：5.31 GB
已预留显存：5.40 GB

模型生成之后：

已分配显存：5.32 GB
已预留显存：18.94 GB
![图片](images/2%20Quanto.png)

### 不量化 KV-cache
分词和模型生成之前：
已分配显存：5.31 GB
已预留显存：5.40 GB

分词之后：

已分配显存：5.31 GB
已预留显存：5.40 GB

模型生成之后：

已分配显存：5.32 GB
已预留显存：55.99 GB
![图片](images/3%20None.png)
