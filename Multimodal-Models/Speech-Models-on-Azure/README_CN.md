# Azure 上的语音模型：Whisper 微调、唤醒词、长语音合成、转写文本中的个人信息、会议转写与 Voice Live 组件

[![Area: Multimodal Models](https://img.shields.io/badge/Area-Multimodal%20Models-0078D4)](../README.MD) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](README.md) | **中文**

## 目的

七个语音项目，每个一章：

1. 怎么针对医疗这类专业词汇微调 Whisper 语音转文字？见 [STT-SFT](STT-SFT/)。
2. 怎么训练一个不会被发音相近的词误唤醒的唤醒词检测器？见 [voice-wake-word](voice-wake-word/)，用的是难负样本挖掘。
3. 微软 VibeVoice 生成长时、多说话人语音的效果如何，怎么运行？见 [VibeVoice-TTS](VibeVoice-TTS/)。
4. 怎么用 Microsoft Presidio 和 Azure AI Language 找出并遮盖语音转写文本里的中文个人信息？见 [Chinese-PII-With-Azure-Speech-Service](Chinese-PII-With-Azure-Speech-Service/)。
5. 远场英文会议录音，哪条 Azure 语音路径转写错误最少、流式输出多快？[Meeting-Transcription-AMI-English](Meeting-Transcription-AMI-English/) 在四段 AMI 会议片段 上实测了六条路径的词错误率和流式延迟。
6. Azure Voice Live 能接哪些语音识别、模型和音色组件，每个组件在 JSON 里写哪个确切的 API 值？见 [Azure-Voice-Live](Azure-Voice-Live/)。
7. 如何在 Azure GPU 虚拟机上端到端验证开源语音识别路线（Qwen3-ASR）——FLEURS 中文 CER 基线、长音频分块、微调策略与 vLLM/SGLang/TensorRT-LLM 推理对比？见 [Qwen3-ASR-Training-Inference-Validation-on-Azure](Qwen3-ASR-Training-Inference-Validation-on-Azure/)。

每一章在 2026-12-07 之前都是独立项目，移到这里时文件没有改。章节里的模型、库版本和结果以写作当时为准。

基于 Voice Live API 的语音智能体见 [AI Agents：语音智能体](../../Agents/README.md#voice-agents)。
