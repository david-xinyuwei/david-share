# 微调 STT 模型 Whisper

[![Area: Multimodal Models](https://img.shields.io/badge/Area-Multimodal%20Models-0078D4)](../../README.MD) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

 本文介绍如何用 Huggingface 上的一个医疗语音识别专用数据集，微调 OpenAI 的 Whisper 语音转文字（STT）模型。我们会演示如何让 Whisper 更好地理解和转写医学术语，让它在医疗相关的语音识别中更有用。本文列出的步骤不用于任何形式的临床用途、医疗诊断或患者护理，也不提供或支持任何商业用途。

#### 

#### **微调流程概览**

 

1. 选择合适的数据集
2. 微调 Whisper 模型
3. 评估微调后的模型
4. 用 Web 应用演示模型

#### 第 0 步：准备环境

 
开始微调之前，请确认已具备以下条件：

**硬件要求：**

- GPU：微调必需，建议显存 24GB 或以上。

  **软件和账号：**

- Huggingface 账号：用于访问模型和数据集。

- Weights & Biases（wandb）账号：建议使用，用于跟踪实验。

#### 

#### **第 1 步：选择数据集**

 
我们使用 Huggingface 上一个特定的医疗语音识别数据集：

- 数据集名称：`yashtiwari/PaulMooney-Medical-ASR-Data`
- 数据集特点：包含音频录音和对应的转写文本，侧重医学术语。

![图片](images/wx-0bf81452b3e8.webp)

####  

#### **ASR 组件概览**

 
ASR 主要包含三个组件：

1. **特征提取器（Feature Extractor）**：处理原始音频输入。
2. **Tokenizer**：把模型输出后处理成文本。
3. **模型**：完成序列到序列（sequence-to-sequence）的映射。

#### **微调步骤**

 

1. **特征提取器**：准备音频数据，确保采样率为 16kHz，并把音频转换成 log-Mel 频谱图。
2. **Tokenizer**：处理文本，把它转换成模型能理解的 token ID。
3. **数据准备**：用 WhisperProcessor 简化特征提取器和 tokenizer 的使用。
4. **数据整理**：用自定义的 data collator 准备训练数据。
5. **评估指标**：用词错误率（WER）评估模型性能。
6. **训练设置**：定义训练参数，开始训练。

#### 训练与评估

 
我们用 Seq2SeqTrainer 训练，并在训练过程中定期评估模型性能。训练完成后，可以把模型推送到 Huggingface Hub，方便分享和使用。



**训练期间的资源开销**

![图片](images/wx-30ac7cfb1ded.webp)

**训练期间的损失函数**

**词错误率（WER）** 是衡量自动语音识别（ASR）系统性能的指标，它计算系统生成的转写文本与参考文本之间的差异。WER 的计算公式如下：

[ \text{WER} = \frac{\text{替换数} + \text{删除数} + \text{插入数}}{\text{参考文本的总词数}} ]

其中：

- **替换数**：系统转写中与参考文本不匹配的词数。

- **删除数**：参考文本中有、系统转写中缺失的词数。

- **插入数**：系统转写中有、参考文本中没有的词数。

- **参考文本的总词数**：参考文本中的词语总数。

  WER 越低，说明模型的转写准确率越高。图中的 WER 值反映了模型在不同训练步数（Step）下的词错误率。

![图片](images/wx-1bac982fb4b0.webp)

从上图可以看出，训练期间损失函数（Training Loss 和 Validation Loss）与词错误率（WER）之间并不总是线性关系。损失函数下降、WER 却上升，可能有以下几个原因：

1. **过拟合**：模型在训练集上表现好（损失函数下降），在验证集上表现差（WER 上升）。这可能是因为模型过度拟合了训练数据，无法很好地泛化到没见过的数据。

2. **损失函数与评估指标不同**：损失函数和 WER 是两种不同的评估标准。损失函数通常基于模型的预测概率，WER 则基于最终的转写结果。模型可能只是在优化损失函数，并没有直接优化 WER。

3. **数据不平衡**：训练集和验证集之间可能存在不平衡，导致模型在某些类型的数据上表现好，在另一些数据上表现差。

4. **随机性与波动**：模型性能在训练的不同阶段会有波动。即使损失函数整体呈下降趋势，WER 也可能在某些步暂时上升。

5. **超参数设置**：学习率、batch size 等超参数的设置会影响训练过程。学习率过高时，模型在训练中可能变得不稳定。

   要进一步分析，可以考虑以下措施：

- 检查训练集和验证集的分布，确保两者一致。

- 调整学习率、batch size 等超参数。

- 使用早停（early stopping）策略防止过拟合。

- 监控更多评估指标，全面了解模型性能。

  实验结果相当不错：

![图片](images/wx-ed1125ccfe1d.webp)


## 代码

见 code.ipynb


*参考*：

*https://medium.com/@mahendra0203/fine-tuning-an-ai-speech-to-text-model-for-medical-transcription-b05397e0e1e1*

*https://github.com/mahendra0203/whisper-finetuning/tree/main*
