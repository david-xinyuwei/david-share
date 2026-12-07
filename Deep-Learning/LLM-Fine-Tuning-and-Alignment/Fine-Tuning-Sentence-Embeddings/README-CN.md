# 为特定领域的 RAG 微调句子 Embedding 模型

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

语义检索是现代检索增强生成（RAG）和搜索系统的基础。`all-mpnet-base-v2`、`text-embedding-3` 这类通用 embedding 模型在很多开放领域任务上效果不错，但部署到范围窄、领域专用的场景时，往往力不从心。结果是：

- **Top-k 召回噪声大：** 无关文档经常出现在排名靠前的搜索结果里。
- **浪费 LLM token：** 大语言模型要处理过滤得不好的上下文，计算成本上升，还经常生成跑题或不准确的回答。

本仓库以 AI 职位搜索为例，提供一条完全可复现的流水线，用你的领域数据 **微调句子 embedding（bi-encoder）**。我们演示领域适配（通过对比学习）如何提升召回率和下游回答的准确率，并提供脚本，在微调前后对性能做定量和定性对比。

------


## 为什么要微调 Embedding？

现代搜索和 RAG 流水线主要由三个模块组成：

1. **Embedding/召回**
   把查询和文档转换成稠密向量，捕捉语义相似度。
2. **候选筛选/ANN 搜索**
   用近似最近邻搜索快速取回 Top-k 候选（例如 FAISS、Redis、Milvus、pgvector）。
3. **LLM（重排/生成）**
   读取检索到的段落，生成最终回答。

如果 embedding 模型没有针对你所在领域的术语和意图做适配，第 1 步往往会失败：

- 召回了相关但并不切题的文档（“语义相似 ≠ 功能相似”）
- 漏掉关键的领域匹配（例如特殊技能、缩写）

**解决方法：**
用对比学习微调 embedding 模型，按你所在领域的逻辑，把正样本的查询-文档对映射得更近，把负样本推得更远。

------

## 本仓库的特点

- **端到端脚本：** 完整的命令行工作流：数据准备 → 模型训练 → 构建语料库 → 检索评估 → RAG 聊天机器人对比 → 定量 CSV 报告。
- **开箱即用：** 所有脚本都是自包含的，环境和依赖完全可复现。
- **基于真实（招聘/求职）数据：** 很容易迁移到其他领域（客服、法律、医疗、电商等）
- **既有指标，也有可解释性：** 不仅给出召回指标（Hit@K、MRR），还能逐个查询查看召回了哪些文档，并排对比 LLM 的输出。
- **可扩展的语料评估：** 不只在玩具数据上，还能在更大的候选池（800–10,000+ 篇文档，取决于你的数据）上测试搜索的稳健性。
- **同时支持 GPU 和 CPU 环境**

------

## 流水线概览

```
Data Preparation                   Training                         Evaluation
                                                                                        │
                                                                                    Retrieval + RAG
                                                           │   Offline metrics (Hit@K, MRR),                   │
                                                           │   Batch CSV/report for every query,               │
                                                           │   Per-query document / answer comparison          │
```



------

## 快速开始

1. **克隆仓库并创建环境**

   ```
   conda create -n rag_demo python=3.11 -y
   conda activate rag_demo
   pip install -r requirements.txt
   ```

   

2. **微调 embedding 模型**

   ```
   python 1_train_embedding.py \
     --base_model sentence-transformers/all-distilroberta-v1 \
     --epochs 5 --bsz 8
   ```

   

3. **构建候选语料库**

   ```
   python 0_build_corpus.py --size 800
   # (Or scale up, e.g. --size 3000 if you have more negatives)
   ```

   

4. **计算并对比检索指标**

   ```
   python 2_eval_retrieval.py
   # See performance jump: Hit@10, MRR@10, etc.
   ```

   

5. **为所有查询生成批量报告**

   ```
   3-rag_batch_eval.py
   ```
   
   查看生成的 csv 文件：
   
   ![图片](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/LLM-Fine-Tuning-and-Alignment/Fine-Tuning-Sentence-Embeddings/images/1.png)

------

## 结果：为什么值得微调

**在 800 篇文档的开放领域候选池上：**

| 指标   | 基线     | 微调后    | Δ      |
| ------ | -------- | --------- | ------ |
| Hit@1  | 0.275    | **0.598** | +32 pp |
| Hit@3  | 0.392    | **0.775** | +38 pp |
| Hit@10 | 0.529    | **0.892** | +36 pp |
| MRR@10 | 0.351    | **0.694** | +0.34  |

- **微调前：** LLM 的回答经常被无关内容冲淡，Top-3 候选可能全部跑题；正确的 JD 排在很后面，甚至没被召回。
- **微调后：** 正确的 JD 几乎总是排在第一；回答精准、切题，也更省 token。

有了这份并排对比的 CSV（rag_compare_report.csv），任何评审者都能轻松看出，微调修复了之前的哪些失败点。

------

## 文件/脚本结构

```
.
├─ 0_build_corpus.py           # Fast corpus build (no repeat, flexible size)
├─ 1_train_embedding.py        # Supervised contrastive fine-tuning
├─ 2_eval_retrieval.py         # Quantitative recall metrics
├─ 3-rag_batch_eval.py         # Batch RAG comparison, baseline vs fine-tuned, written to one CSV
├─ corpus.jsonl                # Document pool for retrieval
├─ runs/finetuned/final/       # Output directory for fine-tuned model
└─ rag_compare_report.csv      # Per-query side-by-side CSV results
```



------

## 自定义

- **你的数据：**
  把训练三元组换成你业务中的（query, positive, negative）样本对——客服、法律问答、代码搜索等。
- **模型选择：**
  可以换成任何与 Huggingface 兼容的双编码器（dual-encoder）模型；支持 base 及更大的模型（例如 e5-base、bge-large）。
- **语料库规模：**
  用 `0_build_corpus.py --size N` 调整，模拟真实规模。
- **评估：**
  把批量评估扩展到真实的查询/日志，或接入下游 LLM API（OpenAI、Azure 等）

------

## 致谢

- [sentence-transformers](https://www.sbert.net/)
- [HuggingFace Datasets](https://huggingface.co/datasets)
- [datastax/linkedin_job_listings](https://huggingface.co/datasets/datastax/linkedin_job_listings)
- 借鉴了业界 RAG、企业搜索和开源 LLM 研究中的最佳实践。

------

## 适合谁？

- 需要容易复现的微调流程和证据的 MLE、搜索/NLP 工程师
- 业务/产品相关方：不仅能“看到数字”，还能逐个查询审查改进效果
- 所有关注 RAG/语义搜索、希望有扎实实践保障的人

------

**祝微调顺利！** 🚀
欢迎提交 PR、issue 和建议。
