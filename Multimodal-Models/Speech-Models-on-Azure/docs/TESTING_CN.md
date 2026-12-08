# 测试说明

[English](TESTING.md) · 返回 [README](../README_CN.md)

本页说明主题目录的离线测试套件和章节验证脚本分别能证明什么、怎么运行，以及哪些内容不在离线测试范围内。

## 检查项总览

| 检查项 | 命令 | 依赖条件 | 能证明什么 | 不能证明什么 |
|---|---|---|---|---|
| 主题目录离线测试 | `python -m unittest discover -s tests -v` | 仅 Python 3.10+ 标准库 | 7 个章节目录及中英文 README 完整存在；全部 24 个章节 `.py` 脚本语法可解析；两份 Notebook 为有效 JSON 且含保存输出；根 README 实现效果列表中的关键数字与对应章节文件及 JSON 证据一致；`eval_asr_metrics.py` 纯 Python 指标函数计算 WER、CER、编辑距离与热词召回率准确 | Azure 服务、GPU、Hugging Face 下载或第三方包能在目标环境直接跑通 |
| 第 7 章本地测试套件 | `cd Qwen3-ASR-Training-Inference-Validation-on-Azure && python scripts/run_harness_tests.py` | 仅 Python 3.10+ 标准库（在 `127.0.0.1` 启动本地 mock HTTP 服务） | 编译检查第 7 章 `scripts/` 下全部脚本、验证 `eval_asr_metrics.py` 命令行接口，以及 `benchmark_endpoint.py` 对 mock HTTP 200 和 503 响应的处理 | 真实 Qwen3-ASR 模型加载、GPU 吞吐或 vLLM 服务启动 |
| 第 7 章仓库自检 | `cd Qwen3-ASR-Training-Inference-Validation-on-Azure && python scripts/validate_public_repo.py` | 仅 Python 3.10+ 标准库 | 第 7 章结果 JSON 可解析、必要文档存在且通过第 7 章公开仓库检查 | 第 7 章以外的内容 |
| 各章在线 GPU / Azure 实测 | 见各章节独立 README | Azure GPU VM（A10 / A100 / H100 NVL）、Azure AI Language 或 Azure Speech / Foundry / OpenAI 凭据、外部数据集或 Git LFS 文件 | 在你的订阅与音频上的实际训练、推理延迟、PII 脱敏或流式转写效果 | 本离线套件不执行在线调用 |

## 离线测试明细

```powershell
python -m unittest discover -s tests -v
```

共 17 项测试，不调用云端 API、不下载权重，也无需 GPU 或第三方依赖包。

| 测试类 | 测试数 | 断言内容 |
|---|---:|---|
| `ChapterStructure` | 3 | 7 个章节目录全部存在；每章的中英文 README 均非空；根 README 双语页、测试说明、Notebook、Presidio Streamlit 应用、AMI `scores.md`（含 24 份转写与 4 份参考文本）、Voice Live 离线 HTML 及 Qwen3-ASR 核心 JSON 证据均存在且非空 |
| `PythonSyntaxAndNotebooks` | 2 | 第 4 章（8 个）和第 7 章（16 个）共 24 个 `.py` 脚本均可通过 `ast.parse` 解析；`STT-SFT/code.ipynb`（24 个单元格）与 `voice-wake-word/Wake_Word_Hard_Negative_Mining.ipynb`（41 个单元格）均为有效 JSON 且保留代码单元格与输出 |
| `ChapterEvidenceParity` | 8 | 逐章核对根 README 摘要与原始证据：Whisper Notebook 的 WER/划分/耗时、唤醒词样本数/召回率/ONNX 加速比、VibeVoice 的 90 分钟 / 4 说话人 / 7.5 Hz / 20 GB 参数、Presidio 8 个脚本中的 7 种脱敏算子与 `0.35` 阈值、AMI `scores.md` 中 6 条路径的 WER 与延迟、Voice Live 6 个 STT / 4 类 LLM-SLM / 6 个 TTS 字面量与 5 条流水线、Qwen3-ASR 原始 JSON 指标（FLEURS CER、CUDA Graph P50、180 s 坍缩、LoRA CER、c32/c128/c256 并发扫测、数据加载剖析），并自动检查 `## Results` 列表内每个多位数或小数均存在于章节文件中 |
| `AsrMetricsPureFunctions` | 4 | 直接导入 `Qwen3-ASR-Training-Inference-Validation-on-Azure/scripts/eval_asr_metrics.py`，验证完全匹配时 WER/CER 为 0、中文标点清洗与 CER 计算、英文编辑距离与空参考文本边界、以及热词不在参考文本中时的过滤逻辑 |

## 离线测试未覆盖的范围

- **Git LFS 二进制内容**：`Meeting-Transcription-AMI-English/clips/*.wav`、`manifest.json`、`scores.json` 以及 `VibeVoice-TTS/2508.19205v1.pdf` 由 Git LFS 托管，在执行 `git lfs pull` 前本地可能只是指针文件。
- **仓库外数据集与模型权重**：`yashtiwari/PaulMooney-Medical-ASR-Data`（第 1 章）、`.npy` 特征文件与 49.2 分钟 Santa Barbara 测试音频（第 2 章），以及 Hugging Face 模型权重（第 1、3、7 章）。
- **在线 Azure 服务与 GPU 运行时**：Azure AI Language（第 4 章）、Azure AI Foundry / Speech / OpenAI 接口（第 5、6 章）、PyTorch / Transformers / vLLM / ONNX Runtime 运行时（第 1、2、3、7 章）。
- **截图内像素数值**：仅出现在截图中的结果（如 `Chinese-PII-With-Azure-Speech-Service/1.webp` 中识别出的 5 处中文 PII，或 `STT-SFT/images/wx-1bac982fb4b0.webp` 中的训练表格，与 `STT-SFT/code.ipynb` 保存的输出是同一张表）采用人工核对，不做 OCR 测试。
