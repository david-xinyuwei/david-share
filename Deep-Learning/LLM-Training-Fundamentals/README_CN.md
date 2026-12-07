# 大模型训练基础：并行、精度、优化器与预训练

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](README.md) | **中文**

## 目的

一次训练能不能装进显存、能不能按时跑完，取决于几项选择：模型和数据怎么切到多张 GPU 上，每部分用什么数值精度，用哪种优化器、它的状态放在哪里，序列怎么拼成批次，预训练用什么数据和框架。本目录每项选择一章。

1. DP、TP、PP、ZeRO 分别怎么切分模型，GPU 之间 NCCL 做了什么？见 [Distributed-Training-Parallelism-Guide](Distributed-Training-Parallelism-Guide/)。
2. MoE 模型做专家并行时，DeepSeek 的 DeepEP 怎么在 GPU 之间搬运 token？见 [DeepEP](DeepEP/)。
3. 训练和推理的哪些部分可以用 FP16 或 BF16，靠什么保持数值稳定？见 [Automatic-Mixed-Precision-in-AI](Automatic-Mixed-Precision-in-AI/)。
4. 一次训练该选哪种优化器？见 [Optimizers](Optimizers/)。
5. 无填充（padding-free）拼批怎样避免在填充 token 上做计算，什么情况下能用？见 [Padding-Free](Padding-Free/)。
6. 预训练、继续预训练和指令预训练有什么区别？见 [Pre-Training-Methods-Explained](Pre-Training-Methods-Explained/)。
7. 用 Megatron-DeepSpeed 或 Hugging Face Nanotron 怎么搭一次 GPT-2 预训练？见 [Pretraining-Frameworks-Megatron-Nanotron](Pretraining-Frameworks-Megatron-Nanotron/)。
8. 怎么从网页归档（WARC 文件）里筛出预训练数据集？见 [Make-High-Quality-Dataset-From-WARC](Make-High-Quality-Dataset-From-WARC/)。
9. 多节点分布式训练如何用 Azure CycleCloud 搭配 Slurm 调度，适用于哪些场景？见 [Azure-CycleCloud-for-AI-Training](Azure-CycleCloud-for-AI-Training/)。

每一章在 2026-12-07 之前都是独立项目，移到这里时文件没有改。章节里的库版本、模型和数字以写作当时为准，复用命令前请先核对最新文档。

微调与对齐见 [LLM-Fine-Tuning-and-Alignment](../LLM-Fine-Tuning-and-Alignment/)；强化学习见 [LLM-RL-Training-and-Reasoning](../LLM-RL-Training-and-Reasoning/)。
