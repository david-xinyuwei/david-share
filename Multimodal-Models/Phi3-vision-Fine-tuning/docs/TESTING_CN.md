# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.MD)

本页说明本主题目录中离线检查验证了什么、如何运行、每个测试类的断言内容，以及哪些项不在离线测试范围内。

## 两类检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线检查 | `python -m unittest discover -s tests -v` | 仅需 Python 3.10+ 标准库 | 根目录文件与精确文件名（`README.MD`、`README-CN.md`）、3 个未改动的子章节目录和双语 README、5 个子章节 `.py` 脚本的语法与接口约定、`docs/EXPLANATION.md` 中嵌入 Python 代码的语法、`fix_mrz_country_code` 辅助函数逻辑、Notebook 的 JSON 完整性与已保存输出，以及 `README.MD` 实现效果数字与源文档/章节的一致性 | GPU 训练、Hugging Face 下载或推理能否在你的环境中运行 |
| 实机 GPU 训练或推理 | [操作步骤](../README-CN.md#操作步骤) 及各章节 README 中的命令 | Azure GPU VM（H100 NVL 94 GB 或 A100 80 GB）、Hugging Face 数据集/模型与各章节 Python 依赖 | 在你的硬件和依赖版本上的端到端训练收敛或推理输出 | 未在 CI 中自动执行 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

全部 14 个测试仅使用 Python 标准库，不发起网络、Azure 或 GPU 调用。

| 测试类 | 数量 | 断言的内容 |
|---|---:|---|
| `HubStructure` | 3 | `README.MD`（保持大写 `.MD`）、`README-CN.md`、4 份 `docs/` 文档、根目录全部 13 张原始图片、3 个子章节目录（`SFT-Phi-4-mm/`、`Use-Unsloth-to-fine-tune-VLM/`、`Phi3-vision-Inference-on-Edge/`）及其 EN/CN README、`requirements.txt` 与 Notebook 均存在；`docs/*.md` 均包含返回根 README 的链接 |
| `ChapterScriptsASTAndContracts` | 4 | 全部 5 个子章节 `.py` 脚本通过 `ast.parse` 语法检查；`1phi3v.py` 定义了 `run`、`_complete`、必需参数 `-m`/`--model_path` 以及 `FileNotFoundError` 检查；4 个护照 OCR 对比脚本指向文档记录的 Hugging Face 模型 ID、默认 `num_runs = 3` 且采用确定性解码（`do_sample=False` 或 `temperature=0`）；从 `Phi3-vision-Inference-on-Edge/README.MD` 提取的 `fix_mrz_country_code` 函数能剥离国家码前缀（`USAGUPTA` -> `GUPTA`、`CHNWEI` -> `WEI`）并保留普通姓氏和纯国家码 |
| `NotebookAndExplanationCodeIntegrity` | 2 | `Phi3-vision-Inference-on-Edge.ipynb` 为合法 JSON 且含 14 个 cell，保留 2024 年 6 月实测输出（`Wed Jun 26`、`v0.5.0.post1`、`7.7732 GB`、`2.96 seconds`）；`docs/EXPLANATION.md` 中的 3 段嵌入 Python 代码均能通过 `ast.parse`，并引用了 Burberry 数据集、`microsoft/Phi-3.5-vision-instruct` 与 `/root/phi35v-saved_models/best_model` |
| `EvidenceNumberParity` | 5 | `README.MD` 与 `README-CN.md` 均包含 4 个编号问题和 4 个编号结果；结果 1 至结果 4 的核心数字分别逐字存在于 `docs/EXPLANATION.md`、`SFT-Phi-4-mm/readme.md`、`Use-Unsloth-to-fine-tune-VLM/readme.md` 和 `Phi3-vision-Inference-on-Edge/README.MD`；`README.MD` 实现效果编号列表中的每个数字都能回溯到上述源文件 |

## 离线测试不覆盖的范围

- 下载 Hugging Face 数据集（`DBQ/Burberry.Product.prices.United.States`、`facebook/covost2`、`xmcmic/PMC-VQA`、`HuggingFaceM4/DocumentVQA`）或模型权重（`microsoft/Phi-3.5-vision-instruct`、`microsoft/Phi-4-multimodal-instruct`、`unsloth/Qwen2-VL-7B-Instruct`、`microsoft/Phi-3-vision-128k-instruct`）。
- 运行 CUDA kernel、FlashAttention 2、Unsloth 4-bit 训练、vLLM 服务或 ONNX Runtime GenAI 推理。
- 仅出现在 PNG 截图中的指标（例如 `images/6.png` 中的验证损失 `0.11846` 或 `Use-Unsloth-to-fine-tune-VLM/images/4.png` 中的 `76,759 MiB` 显存占用），这些数字通过人工核图并以图片路径引注，而非通过文本正则校验。
