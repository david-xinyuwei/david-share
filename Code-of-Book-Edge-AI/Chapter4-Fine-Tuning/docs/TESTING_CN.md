# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明 `Code-of-Book-Edge-AI/Chapter4-Fine-Tuning` 中各项检查证明的内容、离线测试的运行方式，以及哪些环节需要 GPU 或外部 API 密钥。

## 检查项

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 全部 7 个 `.py` 清单脚本通过 `ast.parse` 语法检查；§4.1 的 `TrainingArguments` 与 `LoraConfig` 参数与书中一致；隔离执行 `4.2.7_phi35_dataset_formatting.py` 的 `format_dataset(row)` 能正确输出 `<|system|>`、`<|user|>`、`<|assistant|>` 与 `eos_token`；`4.3.3_florence2_lora_inference.py` 的 `run_inference` 在图片缺失时能提前拦截；`notes/` 包含 3 条公式、`samples/` 包含全部 7 个有效样例（含 1 条合法 `<OD>` JSONL 与 10 文件适配器清单）；`requirements.txt` 列出 9 个依赖包；两份 `projects/` 副本的日志、Notebook 与图片完整；`README.md` 与 `README-CN.md` 的关键数字和测试数与源文件一致 | `torch`、`transformers`、`peft`、`roboflow` 或 `supervision` 在真实 GPU 上能否完成训练与推理 |
| 章节 GPU 脚本运行 | 安装 `pip install -r requirements.txt` 后运行 §4.1 / §4.2.7 / §4.3.3 脚本 | 带 NVIDIA GPU 的机器（书中实验使用 Azure A100 80 GB / H100）、Hugging Face 访问权限、§4.3.3 所需的 Roboflow API 密钥，以及替换为本地 CSV 与图片路径 | 数据集下载、LoRA 训练循环与 `<OD>` 检测框渲染可端到端运行 | 在更新版本 `transformers` 或 `supervision` 上得到完全相同的损失或 mAP 数值 |
| 随书项目副本 | 打开 [`../projects/Florence-2/`](../projects/Florence-2/) 或 [`../projects/Phi-Model-Family/`](../projects/Phi-Model-Family/) | NVIDIA A100 80 GB 或 H100 NVL GPU（保存的 Notebook 运行所用的 GPU）、Hugging Face 访问权限及 Roboflow API 密钥（LoRA Notebook 所需） | 完整的 LoRA 微调、全参数微调 Notebook 与 vLLM 4-bit 推理可在你的环境运行 | 副本 Notebook 中的旧写法（`from_lmm`、`is_trainable`、缺 `shutil`）不加修改即可直接通过 |

## 离线测试

```bash
python -m unittest discover -s tests -v
```

预期输出：

```text
Ran 13 tests in <n>s

OK
```

全部 13 项测试仅使用 Python 3 标准库，不联网、不使用 GPU，也不调用 Hugging Face 或 Roboflow 服务。

| 测试类 | 数量 | 断言内容 |
|---|---|---|
| `TestScriptSyntaxAndConfigs` | 4 | 全部 7 个 `.py` 脚本存在并通过 `ast.parse`；`4.1.2_training_arguments_full_example.py` 定义 18 项 `TrainingArguments` 参数（单卡批大小 `4 * 2 = 8`、`adamw_8bit`、`1e-4`、`3` epochs），`4.1_training_arguments_snippets.py` 包含 5 段配置（`warmup_steps=500`、`save_total_limit=3`、`bf16=True`），`4.1.10_lora_config.py` 对 7 个投影矩阵配置 `r=16`、`lora_alpha=16`；`4.2.7_phi35_dataset_formatting.py` 为 `microsoft/Phi-3.5-mini-instruct` 配置 4 个特殊标记，隔离执行 `format_dataset` 输出以 `tokenizer.eos_token` 结尾的格式化字符串；`4.3.3_florence2_*` 固定数据集 `box-versus-wheel-auto-dataset` v5、`EPOCHS=30`、`LR=5e-6`、`microsoft/Florence-2-base-ft`（`refs/pr/6`）与 `vlm="florence_2"`，且隔离执行 `run_inference` 在图片缺失时输出 `Error: 图像路径不存在` |
| `TestNotesAndSamples` | 4 | `notes/4.1_training_time_and_batch_size_formulas.txt` 包含 3 条公式；`samples/` 包含全部 7 个文件；§4.2 样例含首次错乱输出、英文 CoT `HomeController`、随机交换片段与 `<|endoftext|>` 片段；`4.3.3_florence2_annotations_sample.jsonl` 为 1 行合法 JSONL（含 `<OD>`、2 个 `wheel` 框与 1 个 `box` 框）；`4.3.3_florence2_adapter_files.txt` 列出 10 个文件（含 `7747264` 字节的 `adapter_model.safetensors`）；`4.3.3_florence2_inference_output.txt` 记录 `<OD>` `bboxes` 与 `result.jpg` |
| `TestSnapshotsAndRequirements` | 3 | `requirements.txt` 列出全部 9 个依赖包；`projects/Phi-Model-Family/` 保留双语说明、2 张 `.webp` 图与 Phi-4 4-bit vLLM 日志数值（`8.5107 GB`、`4.4306` 秒、`1.58` req/s、`1152` tokens、`260.01` tokens/s）；`projects/Florence-2/` 保留全部 7 份文档与 Notebook、Florence-2 架构图及 Notebook 保存的实测指标（`1,929,928` / `272,733,896` / `0.7076%`、30 轮损失、`map50_95: 0.88`、`map50: 0.95`、`map75: 0.93`、DocumentVQA `0.8966` / `0.7106`、BlueJay `3.4285` 至 `2.1209`） |
| `TestEvidenceParity` | 2 | 来自脚本、样例与副本日志的 33 个关键数字在 `README.md` 与 `README-CN.md` 中一致出现；`README.md`、`README-CN.md`、`docs/TESTING.md` 与 `docs/TESTING_CN.md` 中的离线测试徽章及 `Ran 13 tests` 预期输出与本模块实际发现的 13 项测试一致 |

## 离线测试未覆盖的范围

- **真实模型加载与 GPU 训练。** 测试仅检查 AST 节点并在隔离环境中运行纯 Python 函数，不会加载 `microsoft/Phi-3.5-mini-instruct`、`microsoft/Phi-3.5-MoE-instruct`、`microsoft/Phi-4` 或 `microsoft/Florence-2-base-ft`/`large-ft`。
- **私有与外部数据集。** 本目录不包含 `/home/david/Phi3.5_20241031_1question.csv`、`/root/BlueJayAnnotation`，测试也不在线下载 Roboflow `box-versus-wheel-auto-dataset` v5 或 `HuggingFaceM4/DocumentVQA`。
- **第三方库版本兼容。** 在较新版 `transformers` 上运行 §4.1 的 `evaluation_strategy`，或运行副本 Notebook 中的旧写法（`sv.Detections.from_lmm`、`param.is_trainable = False`、缺 `import shutil`），需按 [`../README-CN.md`](../README-CN.md#某一步停下来时) 中的对应处理方法调整。
