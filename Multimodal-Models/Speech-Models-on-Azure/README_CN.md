# Azure 语音模型实战：Whisper 微调、唤醒词、VibeVoice 合成、中文 PII 脱敏、AMI 会议转写、Voice Live 与 Qwen3-ASR

[![章节](https://img.shields.io/badge/%E7%AB%A0%E8%8A%82-7%20%E4%B8%AA%E8%AF%AD%E9%9F%B3%E4%B8%93%E9%A2%98-0078D4)](#目的)
[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Whisper%20%C2%B7%20VibeVoice%20%C2%B7%20MAI--Transcribe--2%20%C2%B7%20Qwen3--ASR-0078D4)](#实现效果)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Azure%20A10%20%C2%B7%20A100%20%C2%B7%20H100%20NVL-0078D4)](#操作步骤)
[![实测时间](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B%E6%97%B6%E9%97%B4-2024--06%20%E8%87%B3%202026--10-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-17%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

在 Azure 上搭建语音系统通常要处理 7 类独立的工程问题：领域语音识别微调、低误唤醒率的唤醒词检测、长时多说话人语音合成、转写文本的中文隐私脱敏与本地还原、远场会议转写路径选型、实时 Voice Live API 组件拼装，以及开源 ASR 模型在 GPU 上的训练与高并发推理验证。本主题目录将 7 个语音专题整合在一起，每章回答 1 个具体问题：

1. 在医疗语音数据集上微调 `openai/whisper-medium`，训练 500 步期间损失函数和词错误率（WER）如何变化？见 [STT-SFT](STT-SFT/)。
2. 当已训练好的基线唤醒词模型在测试音频上已经全部输出 0、没有误报可挖时，如何挖掘难负样本，导出 ONNX Runtime 后比 PyTorch 快多少？见 [voice-wake-word](voice-wake-word/)。
3. 微软 VibeVoice 用什么架构生成长时多说话人对话，`VibeVoice-7B` 在 Azure GPU 上需要多大显存？见 [VibeVoice-TTS](VibeVoice-TTS/)。
4. 如何结合 Microsoft Presidio 与 Azure AI Language，对转写文本中的中文个人信息（PII）执行检测、脱敏与本地可逆还原？见 [Chinese-PII-With-Azure-Speech-Service](Chinese-PII-With-Azure-Speech-Service/)。
5. 面对远场英文 AMI 会议录音，6 条 Azure 语音转写路径里哪一条词错误率最低、哪一条流式出字最快？见 [Meeting-Transcription-AMI-English](Meeting-Transcription-AMI-English/)。
6. Azure Voice Live 能组合哪些 STT、LLM/SLM 和 TTS 组件，哪些 JSON 字段取值区分原生音色与外部 Azure Speech 合成？见 [Azure-Voice-Live](Azure-Voice-Live/)。
7. 在单卡 Azure H100 NVL（95 GB）上，开源 Qwen3-ASR 的公开 CER 基线、长音频分块、微调精度与策略，以及 vLLM/SGLang/TensorRT-LLM 推理表现如何？见 [Qwen3-ASR-Training-Inference-Validation-on-Azure](Qwen3-ASR-Training-Inference-Validation-on-Azure/)。

全部答案见 [实现效果](#实现效果)。如需拉取目录、运行 [docs/TESTING_CN.md](docs/TESTING_CN.md) 记录的 17 项离线测试或进入各章复现，请按 [操作步骤](#操作步骤) 执行。基于 Voice Live API 的语音智能体见 [AI Agents：语音智能体](../../Agents/README.md#voice-agents)。

开始之前要知道 4 点：

- **合并时间与原始日期**：这 7 个章节在 2026-12-07 之前都是独立仓库，移入本目录时文件保持原样。各章实测与写作时间跨越 2024-06（第 4 章[首次提交](https://github.com/david-xinyuwei/david-share/commit/560dc60a57e138d0aba7bc6879990aa1b275af24)）至 2026-10，模型、库版本和结果均以各章记录当时为准。
- **预览状态与使用边界**：第 1 章医疗微调不用于临床诊断或商用；第 3 章 VibeVoice 仅限研究与教育用途；第 6 章对照 Voice Live API `2026-01-01-preview` 整理，不含延迟实测与正式报价依据；第 5 章每条路径只跑 1 轮，小于约 1 个 WER 百分点的差距视为未分胜负。
- **离线与在线依赖**：本目录 17 项 `unittest` 与第 7 章本地测试套件只需 Python 3.10+ 标准库；运行各章在线训练或服务则需 [操作步骤](#操作步骤) 所列的 GPU 或 Azure 服务。
- **Git LFS 与外部数据**：第 5 章的 AMI `.wav` 音频、`manifest.json`、`scores.json` 与第 3 章的 `2508.19205v1.pdf` 由 Git LFS 托管；第 1、2、3、7 章的数据集与模型权重需另行下载或准备。

## 实现效果

按章节顺序，7 个结果：

1. [医疗 Whisper 微调在第 200 步将 WER 降至 12.58%](#结果-1医疗-whisper-微调在第-200-步将-wer-降至-1258)：用 5,895 条训练样本和 381 条测试样本微调 `openai/whisper-medium` 500 步（耗时 3,014.6 s），验证集 WER 从第 100 步的 15.59% 降至第 200 步的 12.58%，随后在第 500 步回升至 16.03%，同期训练损失降至 0.012300。
2. [未训练模型难负样本挖掘保持 0 误唤醒，ONNX 推理加速 5.16 倍](#结果-2未训练模型难负样本挖掘保持-0-误唤醒onnx-推理加速-516-倍)：从 49.2 分钟测试音频的 11,812 个窗口中挖出 46 个不确定样本（仅增 0.6% 数据，总样本 8,070），阈值 0.3 下保持 0 误唤醒、验证召回率 99.22%（训练 2.57 s）；导出 341.07 KB ONNX 模型后单样本耗时 0.0175 ms，对比 PyTorch 的 0.0905 ms 提速 5.16x。
3. [VibeVoice 面向 90 分钟 4 说话人合成，VibeVoice-7B 可在单卡 Azure A10 运行](#结果-3vibevoice-面向-90-分钟-4-说话人合成vibevoice-7b-可在单卡-azure-a10-运行)：`VibeVoice-1.5B`（65,536 token 上下文）与 `VibeVoice-7B`（32,768 token 上下文）通过 7.5 Hz 声学分词器（3200x 压缩比）输出 24 kHz 语音；`VibeVoice-7B` 显存占用约 20 GB，已在 Azure A10 与 A100 GPU 虚拟机跑通演示。
4. [Presidio 结合 Azure AI Language 提供 7 种中文 PII 脱敏与可逆还原算子](#结果-4presidio-结合-azure-ai-language-提供-7-种中文-pii-脱敏与可逆还原算子)：8 个 Python 脚本构成的 Streamlit 应用将 Azure AI Language（支持 Azure Global 与 China 21V）接入 Microsoft Presidio，提供 7 种算子（含可逆 `encrypt`）与默认 0.35 阈值，在中文测试句上遮蔽 5 处实体。
5. [MAI-Transcribe-2 以 15.8% WER 领跑 6 条 Azure 远场 AMI 英文会议转写路径](#结果-5mai-transcribe-2-以-158-wer-领跑-6-条-azure-远场-ami-英文会议转写路径)：2026 年 10 月 2 日在 4 段 AMI 片段（282 s，930 个规范化参考词）上，`MAI-Transcribe-2`（`mai-batch`）取得最低 WER 15.8%（147 / 930，整文件中位耗时 6.707 s），`MAI-Transcribe-2-Streaming`（`mai-stream`）领跑流式路径，WER 17.7%（165 / 930）、中位首字 0.789 s、音频结束后最终出字 0.442 s。
6. [Azure Voice Live 在 5 条流水线内映射 6 个 STT 值、4 类 LLM/SLM 与 6 种音色类型](#结果-6azure-voice-live-在-5-条流水线内映射-6-个-stt-值4-类-llmslm-与-6-种音色类型)：对照 API `2026-01-01-preview`，仅 `azure-speech` 支持 Phrase List 与 Custom Speech（最多 10 个语言区域）；`voice.type` 分为 2 类原生音色（OpenAI 10 种、Azure Realtime 30 种）与 4 类外部 Azure Speech 合成，构成 5 个 Azure Speech 入口与 5 条参考流水线。
7. [单卡 H100 NVL 上 Qwen3-ASR 达到 7.09% FLEURS CER，vLLM CUDA Graph 将 P50 压至 69 ms](#结果-7单卡-h100-nvl-上-qwen3-asr-达到-709-fleurs-cervllm-cuda-graph-将-p50-压至-69-ms)：200 条 FLEURS 中文样本上 `Qwen3-ASR-0.6B` 为 7.74% CER、`1.7B` 为 7.09%；180 s 直接输入坍缩至 16 字；BF16 训练出现 NaN，FP32 解码器 LoRA（0.78% 参数）在 80 条样本上达 5.48% CER；vLLM CUDA Graph ON 将短音频 P50 从 Transformers 522 ms 与 vLLM eager 369 ms 压至 69 ms（较 eager 约 5x），8–16 s 音频并发甜点在 c32（395 ms P50、74.9 req/s、100% 成功）。

数据来源：上述全部数字取自 2026 年 12 月 7 日原样归入本目录的 7 个章节——[STT-SFT/code.ipynb](STT-SFT/code.ipynb)（2024 年 10 月 5 日运行）、[voice-wake-word/README-CN.md](voice-wake-word/README-CN.md)（本章 [2025 年 11 月 18 日提交](https://github.com/david-xinyuwei/david-share/commit/4a6527b1b5b65adf3bd26d4a21fe381b59702dbb)）、[VibeVoice-TTS/](VibeVoice-TTS/)（[2025 年 9 月 4 日提交](https://github.com/david-xinyuwei/david-share/commit/dfa2d10b924cb22a8f31150b5b033757314d2cfe)）、[Chinese-PII-With-Azure-Speech-Service/code/presidio_streamlit.py](Chinese-PII-With-Azure-Speech-Service/code/presidio_streamlit.py)（[2024 年 6 月 23 日提交](https://github.com/david-xinyuwei/david-share/commit/492a2e97d78e0aaeea5dfac24d7b5ca83bc0d6ea)）、[Meeting-Transcription-AMI-English/scores.md](Meeting-Transcription-AMI-English/scores.md)（2026 年 10 月 2 日实测）、[Azure-Voice-Live/README-CN.md](Azure-Voice-Live/README-CN.md)（2026 年 8 月 12 日提交）以及 [Qwen3-ASR-Training-Inference-Validation-on-Azure/README-CN.md](Qwen3-ASR-Training-Inference-Validation-on-Azure/README-CN.md) 与其 `results/` 下的原始 JSON（2026 年 6 月 24–26 日实测）。离线一致性校验见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 结果 1：医疗 Whisper 微调在第 200 步将 WER 降至 12.58%

2024 年 10 月 5 日的 Notebook 运行记录（[STT-SFT/code.ipynb](STT-SFT/code.ipynb) 第 18 单元格）使用 `Seq2SeqTrainer`（`fp16=True`、batch size 32、学习率 `1e-5`、500 步、总计 3,014.6 s / 进度条 44:19）在 `yashtiwari/PaulMooney-Medical-ASR-Data`（5,895 条训练、381 条测试）上微调 `openai/whisper-medium`：

| 步数 | 训练损失 | 验证损失 | 验证 WER（%） |
|---:|---:|---:|---:|
| 100 | 0.485900 | 0.194520 | 15.59（原值 15.592566） |
| 200 | 0.103700 | 0.084928 | 12.58（原值 12.575428） |
| 300 | 0.055800 | 0.063316 | 17.38（原值 17.378711） |
| 400 | 0.024400 | 0.063065 | 13.76（原值 13.758146） |
| 500 | 0.012300 | 0.057704 | 16.03（原值 16.027034） |

范围边界：[STT-SFT/code.ipynb](STT-SFT/code.ipynb) 第 2 单元格将上游数据集的 `test` 划分赋给 `train`（5,895 行）、`train` 划分赋给 `test`（381 行）；`STT-SFT/images/wx-1bac982fb4b0.webp` 是第 18 单元格同一张训练表的截图（第 100 步 WER 15.592566，第 500 步 16.027034）。不用于临床诊断或商业场景。

### 结果 2：未训练模型难负样本挖掘保持 0 误唤醒，ONNX 推理加速 5.16 倍

在 [voice-wake-word](voice-wake-word/)（[2025 年 11 月 18 日提交](https://github.com/david-xinyuwei/david-share/commit/4a6527b1b5b65adf3bd26d4a21fe381b59702dbb)）中，针对唤醒词 `"turn on the office lights"` 训练的 3 层 `SimpleFCN`（87,137 参数，28 × 96 mel 输入）在 49.2 分钟 Santa Barbara 测试音频（11,812 个窗口）上已全输出 0，无法直接从已训练模型挖错例。改用随机初始化的未训练 `SimpleFCN` 扫描（得分 0.2670 至 0.9992），筛出 46 个位于 0.3 至 0.5 不确定区间的窗口（占测试窗口 0.4%）作为难负样本：

<img src="voice-wake-word/model_test_results.png" width="900" alt="上下两幅测试音频置信度曲线图，横轴为时间（0 至 3,000 秒），红色虚线标出 0.3 阈值：上图标题为 Baseline Model: NO Hard Negatives (8703 FP @ 0.3)，分数分布在 0.0 至 1.0；下图标题为 Enhanced Model: WITH Hard Negatives (0 FP @ 0.3)，纵轴为 0 至 0.30，所有分数都贴在 0.00。">

图示内容：基线（上）与增强（下）`SimpleFCN` 在 2,952 秒（49.2 分钟）无唤醒词测试音频上的置信度曲线。图标题写的是：阈值 0.3 下基线误唤醒 8703 次，增强模型 0 次。这张图出自更早的一次运行，`voice-wake-word/Wake_Word_Hard_Negative_Mining.ipynb` 的 Results Summary 单元格记录了那次运行（348 个难负样本，基线误唤醒 8,703 次）；下表是另一次运行，两个模型在 0.1 至 0.6 各阈值下误唤醒都是 0。作者绘制，出自 [voice-wake-word/README-CN.md](voice-wake-word/README-CN.md)。

| 模型 | 样本数 | 阈值 0.3 误唤醒 | 阈值 0.3 验证召回率 | 训练耗时（10 轮） | 推理耗时（ONNX 对比 PyTorch） |
|---|---:|---:|---:|---:|---|
| 基线模型 | 8,024 | 0 | 99.38% | 2.63 s | — |
| 增强模型（+46 难负样本） | 8,070 | 0 | 99.22% | 2.57 s | 0.0175 ms 对比 0.0905 ms/样本（5.16x，341.07 KB ONNX，误差 < 1e-6） |

范围边界：训练用 `.npy` 特征文件与 49.2 分钟 `.wav` 测试音频未随仓库分发，准备方式见 [voice-wake-word/DATA_REQUIREMENTS.md](voice-wake-word/DATA_REQUIREMENTS.md)（该说明仍保留早期一轮的 348 个难负样本数字，与保存的 Notebook 和 README 中的 46 个不同）。

### 结果 3：VibeVoice 面向 90 分钟 4 说话人合成，VibeVoice-7B 可在单卡 Azure A10 运行

[VibeVoice-TTS](VibeVoice-TTS/)（[2025 年 9 月 4 日提交](https://github.com/david-xinyuwei/david-share/commit/dfa2d10b924cb22a8f31150b5b033757314d2cfe)）记录了微软基于 Qwen2 双分词器与 4 层 Next-Token Diffusion 的语音合成架构及 Azure GPU Gradio 实测：

| 版本 | LLM 层数 | 隐藏维度 | 上下文窗口 | 音频与分词器规格 | Azure GPU 实测记录 |
|---|---:|---:|---:|---|---|
| VibeVoice-1.5B | 28 | 1,536 | 65,536 token | 24 kHz、约 7.5 Hz 声学 σ-VAE（3200x 压缩，64 维）+ 128 维语义分词器；最长 90 分钟、4 说话人 | 架构规格记录 |
| VibeVoice-7B | 28 | 3,584 | 32,768 token | 同款双分词器 + 4 层扩散头（10–20 步去噪，CFG 约 1.3） | 约 20 GB 显存；在 Azure A10（中文 2/3 说话人）与 A100（中英文）跑通 |

范围边界：中英文效果最好，不支持重叠语音和非语音音频；章节 README 中演示视频链接为 `<resource-id>` 占位符；仅限研究与教育用途。

### 结果 4：Presidio 结合 Azure AI Language 提供 7 种中文 PII 脱敏与可逆还原算子

[Chinese-PII-With-Azure-Speech-Service](Chinese-PII-With-Azure-Speech-Service/)（[2024 年 6 月 23 日提交](https://github.com/david-xinyuwei/david-share/commit/560dc60a57e138d0aba7bc6879990aa1b275af24)）将 Azure AI Language（支持 Azure Global 与 China 21V）作为中文 NER 识别引擎接入 Microsoft Presidio，解决单用 Azure AI Language 无法在 LLM 返回后还原原文的问题：

<img src="Chinese-PII-With-Azure-Speech-Service/3.png" width="900" alt="Presidio Streamlit 演示的 Findings 表，列为 Entity type、Text、Start、End、Confidence：第 0 至 7 行依次为 CREDIT_CARD、CRYPTO、EMAIL_ADDRESS、IBAN_CODE（置信度均为 1），PHONE_NUMBER (212)（0.9998），PERSON Johnson 与 PERSON David（0.9997），DATE_TIME 18（0.9993），最后一行被截断。">

图示内容：Presidio 对 `Chinese-PII-With-Azure-Speech-Service/code/demo_text.txt` 中英文示例文本返回的 Findings 表（Start、End 偏移与该文件一致），列出实体类型、命中文本、字符位置和置信度。这是 Presidio Streamlit 演示的截图，放在 [Chinese-PII-With-Azure-Speech-Service/](Chinese-PII-With-Azure-Speech-Service/) 中，没有注明出处。

- **代码实现**：`code/` 下共 8 个 Python 脚本，提供 7 种脱敏算子（`redact`、`replace`、`synthesize`、`highlight`、`mask`、`hash`、`encrypt`）与 6 个默认 NER 后端，默认接受阈值为 `0.35`（[code/presidio_streamlit.py](Chinese-PII-With-Azure-Speech-Service/code/presidio_streamlit.py)）。
- **中文样本结果（`1.webp`，`mask`）**：在孙悟空测试句中遮蔽 5 处：两个人名、电话号码、11 位银行卡号的后 9 位，以及 `xiyouji.com` 之前的 15 个字符。截图未显示阈值、实体类型和置信度（未记录）。

范围边界：章节内未包含中文精确率/召回率量化评测，效果依据中英文测试截图（`1.webp`、`2.webp`）人工核查。

### 结果 5：MAI-Transcribe-2 以 15.8% WER 领跑 6 条 Azure 远场 AMI 英文会议转写路径

2026 年 10 月 2 日在 4 段 AMI 测试集单远场麦克风片段（总长 282 s、每段 4 位说话人、重叠率 7%–10%、经 `EnglishTextNormalizer` 规范化共 930 个参考词）上每条路径实测 1 轮（原始成绩表见 [Meeting-Transcription-AMI-English/scores.md](Meeting-Transcription-AMI-English/scores.md)）：

| 模型 | 文件标识 | 全部片段 WER | 错误数 / 参考词数 | 首字延迟（s，中位） | 音频结束后终稿（s，中位） | 整文件请求（s，中位） |
|---|---|---:|---|---:|---:|---:|
| MAI-Transcribe-2 | `mai-batch` | 15.8% | 147 / 930 | — | — | 6.707 |
| MAI-Transcribe-2-Streaming | `mai-stream` | 17.7% | 165 / 930 | 0.789 | 0.442 | — |
| gpt-transcribe | `gpt-batch` | 20.5% | 191 / 930 | — | — | 7.707 |
| gpt-live-transcribe | `gpt-live` | 21.3% | 198 / 930 | 2.795 | 1.255 | — |
| Azure AI Speech Fast Transcription | `fast-en` | 22.4% | 208 / 930 | — | — | 7.777 |
| Azure AI Speech real-time | `speech-rt` | 24.8% | 231 / 930 | 3.744（不可比） | 0.583 | — |

范围边界：4 段英文片段各跑 1 轮，小于约 1 个 WER 百分点的差异视为未分胜负；`speech-rt` 该次实测首事件延迟异常偏晚且原因未明，其首字延迟不与其他流式路径直接对比。

### 结果 6：Azure Voice Live 在 5 条流水线内映射 6 个 STT 值、4 类 LLM/SLM 与 6 种音色类型

[Azure-Voice-Live/README-CN.md](Azure-Voice-Live/README-CN.md) 及其单文件离线 HTML（[azure-voice-live-components.html](Azure-Voice-Live/azure-voice-live-components.html)）基于 API `2026-01-01-preview`（2026 年 8 月 12 日提交）梳理听、想、说三层精确 API 值：

| 层级 | JSON / WebSocket 字段 | 数量 | 关键 API 字面量与约束 |
|---|---|---:|---|
| 1. 听（STT） | `input_audio_transcription.model` | 6 | `azure-speech`（默认，唯一支持 Phrase List 与最多 10 个语言区域的 Custom Speech）、`mai-transcribe`、`whisper-1`、`gpt-4o-transcribe`、`gpt-4o-mini-transcribe`、`gpt-4o-transcribe-diarize`；全部在缓冲提交后异步转写 |
| 2. 想（LLM/SLM） | `?model=` | 4 类 | GPT-Realtime LLM、Azure-Realtime LLM、`phi4-mm-realtime` SLM（可听不可原生说，需外接 TTS）与纯文本 LLM/SLM（需同时接 STT 和 TTS） |
| 3. 说（TTS） | `voice.type` | 6 | 2 类原生音色（`openai` 10 种音色独享 `instructions`；`azure-realtime-native` 30 种音色默认 `ava`）对比 4 类外部 Azure Speech 合成（`azure-standard`、`azure-custom`、`azure-personal`、`avatar-voice-sync`） |

范围边界：预览版 API `2026-01-01-preview` 可能变动；`phi4-mm-realtime` 不能原生发声依据文档措辞与计费拆分推断；章节不含实测延迟，计费档位（`pro`、`basic`、`lite` 及未列档预览型号）不构成报价依据。

### 结果 7：单卡 H100 NVL 上 Qwen3-ASR 达到 7.09% FLEURS CER，vLLM CUDA Graph 将 P50 压至 69 ms

结果文件于 2026 年 6 月 25–26 日提交（[7e9699d5](https://github.com/david-xinyuwei/david-share/commit/7e9699d5e21a931d6183a25c0e840876f6f4e0b0) 至 [1a13ff68](https://github.com/david-xinyuwei/david-share/commit/1a13ff68d141db43e95c107840297cf8989b4628)），在一台单卡 Azure 虚拟机（1 × H100 NVL 95 GB，VM 规格未记录）上用公开 FLEURS `cmn_hans_cn` 音频与官方样例实测（[Qwen3-ASR-Training-Inference-Validation-on-Azure/README-CN.md](Qwen3-ASR-Training-Inference-Validation-on-Azure/README-CN.md)）：

<img src="Qwen3-ASR-Training-Inference-Validation-on-Azure/images/solution_architecture.png" width="900" alt="ASR 验证流水线（音频输入、模型、转写、评估、微调、再评估）：Audio Files（重采样为 16 kHz 单声道；WAV、FLAC、MP3）依次经过 VAD + Chunking（切分长录音；重叠与拼接）、Qwen3-ASR（Transformers 或 vLLM；0.6B 或 1.7B）、Raw Transcript 和对照 FLEURS 参考文本的 CER / WER Eval，Error Analysis 与 LoRA / QLoRA SFT（rank 16、fp32；解码器或编码器）再回到 Qwen3-ASR。下方是三道 Validation Gates：Quality（CER / WER、热词召回、有标注时的 DER）、Serving（RTF、P50/P95、吞吐、失败率）和 Training（数据加载剖析、NCCL / checkpoint、量化稳定性），输出为可复现的基线包：指标 JSON、端点压测 JSON、环境信息和证据清单。">

图示内容：第 7 章跑的验证闭环，从音频预处理、Qwen3-ASR 转写、CER / WER 评估，到错误分析和 LoRA / QLoRA 微调，以及结果要通过的质量、服务、训练三道门。图里没有标 GPU，也没有实测数值，实测值见下表。作者绘制，出自 [Qwen3-ASR-Training-Inference-Validation-on-Azure/README-CN.md](Qwen3-ASR-Training-Inference-Validation-on-Azure/README-CN.md)。

| 验证维度 | 实测结果 | 原始证据 |
|---|---|---|
| 公开 FLEURS CER（200 条中文） | `Qwen3-ASR-0.6B`：7.74%（95/200 全对）；`1.7B`：7.09%（102/200 全对） | `results/fleurs_cer_qwen3_asr_0.6b.json`、`1.7b.json` |
| 长音频直接输入（`1.7B`） | 30 s：1.77 s（98 字）；60 s：2.04 s（196 字）；180 s：82.73 s，坍缩至 16 字 | `results/h100/h100_long_audio_test.json` |
| 微调策略（`0.6B` FP32；BF16 报 `grad_norm=nan`） | 全参 SFT（100 条）：200 条验证 CER 恶化至 21.53%；LoRA rank=16（0.78% 参数，43.3 s）：80 条达 5.48%；QLoRA：5.69%；Encoder-only：6.26% | `results/lora_sft_result.json`、`lora_sft_cer.json`、`qlora_sft_result.json` |
| 单请求推理延迟（`1.7B` 短音频，10 次） | Transformers P50 522 ms；vLLM eager P50 369 ms；vLLM CUDA Graph ON P50 69 ms（较 eager 约 5x、较 Transformers 约 7x）；20 条抽检 CER 5.90% 对比 6.65%（18/20 逐字一致） | `results/cuda_graph_ab.json`、`accuracy_verification.json` |
| 真实 8–16 s FLEURS 并发扫测（vLLM） | c32 甜点：128/128（100%），P50 395 ms，74.9 req/s；c128 批处理上限：512/512（100%），P50 4,279 ms，CER 漂移 0.08%；c256：成功率 89.6% | `results/supplemental_benchmark.json`、`concurrent_cer_benchmark.json` |
| 数据加载瓶颈与推理引擎边界 | 200 条总耗时 0.628 s：GPU 传输 0.310 s（49.4%）高于解码 0.196 s（31.2%）；vLLM 原生支持 Qwen3-ASR，SGLang v0.5.13 未收录，TensorRT-LLM v1.2.1 仅列 Whisper | `results/dataloader_profile.json`、`docs/sglang-trtllm-asr-boundary.md` |

范围边界：公开 FLEURS 样本仅验证工具链，不能代表专有业务音频、热词或说话人分离效果；Gemma 3n E2B-it 需显式文本提示且未完成全量 FLEURS CER 评测；FP8 与多卡 `torchrun` 训练未覆盖。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 第 1 章：加载 5,895 条训练样本与 381 条测试样本，重采样到 16 kHz 并计算 log-Mel 特征 | 主机 `a100vm`，1 × NVIDIA A100 80GB PCIe | 未记录 | 未记录 VM 规格，不计价 |
| 第 1 章：微调 `openai/whisper-medium` 500 步，每 100 步评估一次 | 主机 `a100vm`，1 × NVIDIA A100 80GB PCIe | 3,014.6 s（50.2 分钟） | 未记录 VM 规格，不计价 |
| 第 2 章：把 49.2 分钟测试音频切成 11,812 个窗口并提取特征 | 带 CUDA 的主机（PyTorch 2.0.1+cu118），未记录 GPU 型号 | 16 s | 未记录主机，不计价 |
| 第 2 章：训练基线与增强 `SimpleFCN`，各 10 轮 | 同一主机 | 2.63 s 与 2.57 s | 未记录主机，不计价 |
| 第 2 章：对 11,812 个窗口打分 3 遍（基线测试、未训练模型挖掘、增强模型测试） | 同一主机 | 每遍 2 s | 未记录主机，不计价 |
| 第 2 章：PyTorch 与 ONNX Runtime 推理，各 1,000 次 | 同一主机 | 每样本 0.0905 ms 与 0.0175 ms；总耗时未记录 | 未记录主机，不计价 |
| 第 3 章：在 Gradio 演示中用 `VibeVoice-7B` 合成对话 | Azure A10 GPU 虚拟机与 Azure A100 GPU 虚拟机 | 未记录 | 未记录 VM 规格，不计价 |
| 第 4 章：在 Streamlit 应用中对中英文测试句脱敏 | 虚拟机上的 Streamlit 应用，NER 后端为 Azure AI Language | 未记录 | 未记录虚拟机与 Azure AI Language 的价格 |
| 第 5 章：6 条路径各转写 4 段 AMI 片段（共 282 s 音频），2026 年 10 月 2 日 | Azure AI Speech、Azure AI Foundry 与 Azure OpenAI 终结点，由同一客户端调用 | 整文件路径：每段中位耗时 6.707 至 7.777 s；流式路径按实时速度接收音频；总耗时未记录 | 未记录 Azure AI Speech、MAI-Transcribe-2 与 Azure OpenAI 的价格 |
| 第 7 章：FLEURS CER 基线，每个模型 200 条 | Azure 虚拟机，1 × NVIDIA H100 NVL 95 GB；未记录 VM 规格与区域 | 132.7 s（`0.6B`）、133.0 s（`1.7B`） | 未记录 VM 规格，不计价 |
| 第 7 章：`0.6B` 在 100 条样本上做全参 SFT（FP32，3 轮），再测 200 条 CER | 同一台 H100 NVL 虚拟机 | 训练 69.8 s，CER 校验 325.0 s | 未记录 VM 规格，不计价 |
| 第 7 章：LoRA、QLoRA 与 Encoder-only SFT，每次训练后做 80 条 CER 校验 | 同一台 H100 NVL 虚拟机 | LoRA 43.3 s + 43.2 s；QLoRA 59.8 s + 88.3 s；Encoder-only 28.7 s + 49.2 s | 未记录 VM 规格，不计价 |
| 第 7 章：BF16 与 4-bit NF4 推理，各 80 条 | 同一台 H100 NVL 虚拟机 | 57.6 s 与 77.4 s | 未记录 VM 规格，不计价 |
| 第 7 章：30 s、60 s 与 180 s 音频直接送入 `1.7B` | 同一台 H100 NVL 虚拟机 | 1.769 s、2.044 s 与 82.726 s | 未记录 VM 规格，不计价 |
| 第 7 章：20 条样本准确性校验，Transformers 对比 vLLM | 同一台 H100 NVL 虚拟机 | 12.0 s（Transformers）、2.0 s（vLLM CUDA Graph ON）、8.3 s（CUDA Graph OFF） | 未记录 VM 规格，不计价 |
| 第 7 章：8–16 s 音频上从 c16 到 c256 的并发扫测 | 同一台 H100 NVL 虚拟机 | 未记录 | 未记录 VM 规格，不计价 |
| 第 7 章：采集训练环境信息 | 位于 Canada Central 的 Azure 虚拟机 `a10gpuvm`，以及 WSL2 主机 `winvm2` | 未记录 | 未记录 VM 规格，不计价 |
| 步骤 1：本目录的离线测试 | 你的电脑 | 不到 1 秒（17 项测试用时 0.230 s，2026 年 12 月 9 日实测） | 无 Azure 费用 |

数据来源：第 1 章取自 [STT-SFT/code.ipynb](STT-SFT/code.ipynb) 第 18 单元格的 `train_runtime` 和 `nvidia-smi` 截图 [STT-SFT/images/wx-30ac7cfb1ded.webp](STT-SFT/images/wx-30ac7cfb1ded.webp)（主机 `a100vm`，2024 年 10 月 5 日）；第 2 章取自 [voice-wake-word/Wake_Word_Hard_Negative_Mining.ipynb](voice-wake-word/Wake_Word_Hard_Negative_Mining.ipynb) 保存的计时与进度条；第 3、4 章取自 [VibeVoice-TTS/](VibeVoice-TTS/) 与 [Chinese-PII-With-Azure-Speech-Service/](Chinese-PII-With-Azure-Speech-Service/) 的章节 README；第 5 章取自 [Meeting-Transcription-AMI-English/README-CN.md](Meeting-Transcription-AMI-English/README-CN.md) 与 [scores.md](Meeting-Transcription-AMI-English/scores.md)；第 7 章取自 [fleurs_cer_qwen3_asr_0.6b.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/fleurs_cer_qwen3_asr_0.6b.json)、[fleurs_cer_qwen3_asr_1.7b.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/fleurs_cer_qwen3_asr_1.7b.json)、[sft_v3_log_summary.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/sft_v3_log_summary.json)、[fleurs_cer_finetuned_fp32.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/fleurs_cer_finetuned_fp32.json)、[lora_sft_result.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/lora_sft_result.json)、[qlora_sft_result.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/qlora_sft_result.json)、[encoder_only_sft_result.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/encoder_only_sft_result.json)、[qwen3_asr_0.6b_4bit_cer_comparison.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/qwen3_asr_0.6b_4bit_cer_comparison.json)、[h100_long_audio_test.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/h100/h100_long_audio_test.json) 与 [accuracy_verification.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/accuracy_verification.json) 中的 `elapsed_s`、`runtime_s`、`train_runtime_s`、`transcribe_seconds`、`time_s` 和 `gpu` 字段，以及 [training_env_a10vm.json](Qwen3-ASR-Training-Inference-Validation-on-Azure/results/training_env_a10vm.json) 里的主机名。没有一行同时具备实测耗时和记录在案的 VM 规格：第 7 章的运行文件只记录了 GPU，没有记录 VM 规格，`Standard_NC40ads_H100_v5` 在第 7 章 README 里只是推荐规格。所以这里不按 Azure Retail Prices API（Linux 按需目录价，2026 年 12 月 8 日读取）计算费用。上述数字不含存储、网络、虚拟机空闲时间、模型与数据集下载，也不含 Azure AI Speech、Azure OpenAI 和 Azure AI Language 的用量费用。第 6 章整理的是文档，没有运行记录，所以没有对应的行。

## 操作步骤

拉取本主题目录即可先运行离线检查，再按需进入对应章节执行在线实验或服务。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 稀疏拉取本目录并运行 17 项离线测试 | `git sparse-checkout set Multimodal-Models/Speech-Models-on-Azure` 后运行 `python -m unittest discover -s tests -v` | 数秒 |
| 2 | 本机（可选） | 拉取第 3、5 章的 Git LFS 音频、JSON 与 PDF | `git lfs pull --include "Multimodal-Models/Speech-Models-on-Azure/**"` | 未记录 |
| 3 | 本机（可选） | 运行第 7 章纯标准库 ASR 指标与 mock 端点套件 | `cd Qwen3-ASR-Training-Inference-Validation-on-Azure && python scripts/run_harness_tests.py` | 数秒 |
| 4 | 本机（可选） | 离线查阅第 5 章 AMI 成绩与第 6 章 Voice Live 组件表 | 打开 `Meeting-Transcription-AMI-English/scores.md` 与 `Azure-Voice-Live/azure-voice-live-components.html` | 数秒 |
| 5 | 本机或 Azure GPU VM（可选） | 运行具体章节的在线实验或服务（第 1、2、3、4 或 7 章） | 见下方命令及各章节独立 README | 2.6 s 至 50 分钟（已记录运行） |

前置条件：

- **离线检查（步骤 1、3、4）**：仅需 Git 与 Python 3.10+ 标准库，无需 GPU、Azure 登录、外网 API 或第三方依赖包。
- **Git LFS（步骤 2）**：仅当需要第 5 章 `.wav` 音频、`manifest.json`、`scores.json` 或第 3 章 `2508.19205v1.pdf` 原文件时使用。
- **在线 GPU 实验（第 1、2、3、7 章）**：第 1 章建议 24 GB 以上显存 GPU；第 2 章支持 CPU 或 CUDA（`torch>=2.0.0`）；第 3 章 `VibeVoice-7B` 需约 20 GB 显存（已在 Azure A10 与 A100 验证）；第 7 章在一台 Azure 虚拟机（1 × H100 NVL 95 GB，VM 规格未记录；[该章 README](Qwen3-ASR-Training-Inference-Validation-on-Azure/README-CN.md) 建议单模型 Serving PoC 用 `NC40ads H100 v5`）及 Python 3.11（`qwen-asr[vllm]`）上实测。
- **Azure 服务与账号（第 1、4、5、6 章）**：第 1 章需 Hugging Face 与 Weights & Biases 账号；第 4 章需 Azure AI Language 密钥和终结点（`TA_KEY`、`TA_ENDPOINT`）；第 5、6 章面向 Azure AI Foundry、Azure AI Speech 与 Azure OpenAI 终结点。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/Speech-Models-on-Azure
cd Multimodal-Models/Speech-Models-on-Azure

python -m unittest discover -s tests -v
```

最后一条命令无需 Azure 权限或 GPU，预期结尾输出：

```text
Ran 17 tests in <n>s

OK
```

### 2. 拉取 Git LFS 大文件（可选）

```powershell
git lfs pull --include "Multimodal-Models/Speech-Models-on-Azure/**"
```

预期结果：4 段 AMI `.wav` 音频、`manifest.json`、`scores.json` 及 `VibeVoice-TTS/2508.19205v1.pdf` 从约 130 字节的指针文本替换为真实二进制文件。

### 3. 运行第 7 章离线套件或进入在线章节

```bash
# 第 7 章：零外部依赖本地套件（本地 mock HTTP 服务与 WER/CER 校验）
cd Qwen3-ASR-Training-Inference-Validation-on-Azure
python3 scripts/run_harness_tests.py

# 第 7 章：在 Azure H100 虚拟机启动 vLLM 转写服务（独立 Python 3.11 环境安装 qwen-asr[vllm]）
qwen-asr-serve Qwen/Qwen3-ASR-1.7B --gpu-memory-utilization 0.8 --host 0.0.0.0 --port 8000

# 第 4 章：启动 Presidio + Azure AI Language Streamlit 应用（先配置 TA_KEY 与 TA_ENDPOINT）
cd ../Chinese-PII-With-Azure-Speech-Service/code
streamlit run --server.address 0.0.0.0 presidio_streamlit.py

# 第 3 章：在 Azure A10/A100 虚拟机启动 VibeVoice-7B Gradio 演示（安装 VibeVoice 后）
python demo/gradio_demo.py --model_path vibevoice/VibeVoice-7B --share
```

第 7 章记录的 vLLM 正常启动输出：

```text
INFO: Supported tasks: ['generate', 'transcription']
INFO: Encoder cache initialized with budget of 8192 tokens
INFO: Started server process [PID]
INFO: Uvicorn running on http://0.0.0.0:8000
```

第 1 章与第 2 章请安装各自目录下的 `requirements.txt`，在 Jupyter 中打开 `STT-SFT/code.ipynb` 或 `voice-wake-word/Wake_Word_Hard_Negative_Mining.ipynb` 按序运行。

### 某一步停下来时

| 看到的问题 | 处理方式 |
|---|---|
| AMI `.wav` / `scores.json` 或 `2508.19205v1.pdf` 内容显示为 `version https://git-lfs.github.com/spec/v1` | 执行 `git lfs pull --include "Multimodal-Models/Speech-Models-on-Azure/**"`；不拉 LFS 时直接查看纯文本 [Meeting-Transcription-AMI-English/scores.md](Meeting-Transcription-AMI-English/scores.md) |
| 第 4 章抛出 `RuntimeError: Please fill in the Text Analytics endpoint details` | 设置 `TA_KEY` 和 `TA_ENDPOINT` 环境变量，或在 Streamlit 侧边栏填写 Azure AI Language 密钥与终结点 |
| 第 4 章抛出 `ValueError: Model family <name> not supported` | 在 `presidio_streamlit.py` 中选择已配置的后端（`Azure AI Language`、`spaCy`、`Flair`、`HuggingFace`、`stanza`） |
| 第 2 章提示 `Hard negatives not found` 或缺少 `.npy` / `.wav` 文件 | 按 [voice-wake-word/DATA_REQUIREMENTS.md](voice-wake-word/DATA_REQUIREMENTS.md) 准备正负样本 `.npy` 特征文件与 16 kHz 单声道测试音频 |
| 第 7 章 Qwen3-ASR 微调第 1 步即报 `grad_norm=nan` | 切换为 FP32 训练（`bf16=False, fp16=False, dtype=torch.float32`）；Qwen3-ASR 音频编码器在 BF16 训练下会产生 NaN |
| 第 7 章缺少 `vllm.inputs.data` 或报错 `ERROR: vLLM CUDA Graph server failed to start` | 新建独立 Python 3.11 环境并执行 `pip install qwen-asr[vllm]`，避免与系统旧包版本冲突 |
| 第 7 章 256 并发出现 `ConnectError('[Errno 24] Too many open files')` | 调高系统文件描述符上限（`ulimit -n`），在线交互场景保持在实测 c16–c32 区间（批处理上限 c128） |
| 第 7 章 180 s 长音频直接输入输出坍缩为极少字符 | 先做 VAD 切分为约 30 s 片段（重叠 1–2 s）再拼接转写结果，避免单请求直传整段长录音 |
| 第 7 章 Gemma 3n 在 `head_dim=256` 触发 SDPA/cuDNN 报错 | 传入 `attn_implementation="eager"` 或使用 PyTorch 2.6+ 与 cuDNN 9.1+，详见 [gemma-3n-audio-feasibility.md](Qwen3-ASR-Training-Inference-Validation-on-Azure/docs/gemma-3n-audio-feasibility.md) |

