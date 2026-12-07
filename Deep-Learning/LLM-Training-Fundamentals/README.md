# LLM Training Fundamentals: Parallelism, Precision, Optimizers and Pre-Training

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README_CN.md)

## Purpose

Whether a training run fits in GPU memory and finishes on time depends on a few choices: how the model and the data are split across GPUs, which numeric precision each part uses, which optimizer is used and where its state lives, how sequences are packed into batches, and which data and framework the pre-training run uses. This folder keeps one chapter per choice.

1. How do DP, TP, PP and ZeRO split a model, and what does NCCL do between the GPUs? See [Distributed-Training-Parallelism-Guide](Distributed-Training-Parallelism-Guide/).
2. How does DeepSeek's DeepEP library move tokens between GPUs for expert parallelism in a MoE model? See [DeepEP](DeepEP/).
3. Which parts of training and inference can run in FP16 or BF16, and what keeps them numerically stable? See [Automatic-Mixed-Precision-in-AI](Automatic-Mixed-Precision-in-AI/).
4. Which optimizer to choose for a training run? See [Optimizers](Optimizers/).
5. How does padding-free batching avoid computing on padding tokens, and when can it be used? See [Padding-Free](Padding-Free/).
6. How do pre-training, continued pre-training and instruction pre-training differ? See [Pre-Training-Methods-Explained](Pre-Training-Methods-Explained/).
7. How is a GPT-2 pre-training run set up with Megatron-DeepSpeed or with Hugging Face Nanotron? See [Pretraining-Frameworks-Megatron-Nanotron](Pretraining-Frameworks-Megatron-Nanotron/).
8. How is a pre-training dataset filtered out of web archives (WARC files)? See [Make-High-Quality-Dataset-From-WARC](Make-High-Quality-Dataset-From-WARC/).
9. How does Azure CycleCloud integrate with Slurm for multi-node distributed AI training, and when does it fit? See [Azure-CycleCloud-for-AI-Training](Azure-CycleCloud-for-AI-Training/).

Each chapter was a standalone project until 7 December 2026 and was moved here with its files unchanged. Library versions, models and numbers in a chapter are those of the date it was written; check current documentation before reusing a command.

For fine-tuning and alignment see [LLM-Fine-Tuning-and-Alignment](../LLM-Fine-Tuning-and-Alignment/); for reinforcement learning see [LLM-RL-Training-and-Reasoning](../LLM-RL-Training-and-Reasoning/).
