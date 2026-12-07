# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明 `Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models` 中各项检查证明的内容、离线测试的运行方式，以及哪些实验需要 NVIDIA GPU 环境。

## 检查项

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 全部 14 个 `.py` 脚本（5 个随书清单脚本与 9 个快照脚本）通过 `ast.parse` 语法检查；根目录脚本保留文档化超参数；`get_organ_prompt` 与 `dice_loss` 在隔离环境下符合代码逻辑；`7.1.1_passport_ground_truth.json`（或 Git LFS 指针）与 `7.1.1_passport_ocr_prompt.txt` 共享相同的 13 个字段键；2 份 `samples/` 模板、3 份 `requirements.txt` 与 3 个 `projects/` 快照（含 14 个单元格的 Notebook 与 Dice 均值验算）均与记录数字一致；双语 README 链接完整且测试数一致 | `Phi-3.5-vision-instruct`、`Qwen2-VL`、`Phi-4-multimodal`、`vllm`、`onnxruntime_genai` 或 `BiomedParse` 能否在你的 GPU 上实时跑通 |
| §7.1.1 护照 OCR 多模型推理脚本 | `python projects/Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b.py <passport.jpg>`（或 `test_qwen2vl_7b_awq.py`、`test_qwen2vl_2b.py`、`test_phi4mm.py`） | NVIDIA GPU（按模型需 8 GB 至 80 GB 显存；书中对比使用 A100 80 GB）、Hugging Face 访问权限与本地护照测试图 | 所测图像上的实时推理耗时、峰值显存、3 次运行一致性与字段抽取结果 | 其他国家护照版式或多语种证件的准确率 |
| §7.1.2 Burberry 数据准备与 Phi-3.5-vision 微调 | 先执行 `python 7.1.2_burberry_download_dataset.py`，再按 `projects/Phi3-vision-Fine-tuning/README.MD` 完整循环训练 | NVIDIA GPU 虚拟机（书中采用 Azure `NC40ads_H100_v5`，H100 NVL 94 GB）、Hugging Face Hub、`flash-attn` 与 Weights & Biases（`wandb`） | 数据集下载、CSV 生成以及 `microsoft/Phi-3.5-vision-instruct` 在你的机器上可执行训练 | 非 Burberry 商品目录的收敛损失或识别准确率 |
| §7.3 BiomedParse 2D / 3D 微调 | 在克隆后的 `microsoft/BiomedParse` 仓库内运行 `python finetune_2d.py` / `python finetune_3d.py` | 24 GB 及以上显存的 NVIDIA GPU（书中采用 Azure `Standard_NV36ads_A10_v5`，A10 24 GB）、`biomedparse_v2.ckpt`（4.4 GB）及 CT-AMOS 2D/3D 数据 | 你的数据集上 2D CT 器官与 3D 肾上腺微调前后的 Dice 变化 | 临床表现，或未修改的 `projects/BiomedParse-Fine-Tuning/finetune_3d.py` 末尾汇总打印错误在运行期是否跳过 |

## 离线测试

```bash
python -m unittest discover -s tests -v
```

预期输出：

```text
Ran 15 tests in <n>s

OK
```

全部 15 项测试仅使用 Python 3 标准库，不联网、不使用 GPU，也不访问 Hugging Face。

| 测试类 | 数量 | 断言内容 |
|---|---|---|
| `TestScriptSyntaxAndPureLogic` | 4 | 全部 14 个 `.py` 脚本（5 个根目录随书脚本与 9 个 `projects/` 内脚本）存在并通过 `ast.parse`；根目录脚本保留记录的模型、路径与超参数（`lr=5e-5`、`gradient_accumulation_steps = 64`、`eval_steps = 150`、`NUM_EPOCHS = 100`、`LEARNING_RATE = 1e-5`、`BATCH_SIZE = 1`、`output/finetune_3d/final.pth`）；提取执行的 `get_organ_prompt` 将 `slice025_left_kidney.png` 映射为 `"left kidney"`、`slice030_liver.png` 映射为 `"liver"`；提取执行的 `dice_loss` 在最小假张量下满足匹配预测趋近 `0`、反向预测升高的数学性质；3 份 `requirements.txt` 包含预期依赖包（根目录 9 个、推理快照 9 个、BiomedParse 5 个） |
| `TestDataPromptsAndSamples` | 4 | `7.1.1_passport_ground_truth.json` 为合法 JSON（或合法 Git LFS 指针），且包含全部 13 个字段（`Surname="GUPTA"`、`Given_Names="RAHUL RAM"`、`Passport_No="31195855"`、`Code="USA"`）；`7.1.1_passport_ocr_prompt.txt` 内嵌 JSON 模板与上述 13 个字段键完全一致；`samples/7.1.2_phi3_vision_training_sample_format.txt` 保留 `<|user|>`、`<|image_1|>`、`<|assistant|>`、`{title}`、`{category3_code}` 与 `{full_price}` 占位符；`samples/7.3.3_biomedparse_2d_data_layout.txt` 保留 `train/`、`train_mask/`、`test/`、`test_mask/` 目录与示例文件名 |
| `TestProjectSnapshotsIntegrity` | 4 | 3 个 `projects/` 目录均含双语 README、`2026-09` 快照头与原仓库位置链接；`projects/Phi3-vision-Inference-on-Edge/` 保留 2026 年 1 月 5 模型护照 OCR 对比表（`15.49GB`、`32.94s`、`13/13 (100%)`、`6.49GB`、`1.27s`、`6.36s`、`11.34s`、`11/13 (85%)`）及合法的 14 单元格 Notebook 输出（`NVIDIA A100 80GB PCIe`、`8.578864812850952`、`v0.5.0.post1`、`7.7732 GB`、`2.96 seconds`）；`projects/Phi3-vision-Fine-tuning/` 保留 `NC40ads_H100_v5` 配置、训练超参及 `$115.00` Nike 球鞋验证输出；`projects/BiomedParse-Fine-Tuning/` 保留 `Standard_NV36ads_A10_v5` / A10 24 GB 配置、2D/3D Dice 表并验算均值（`42.5% -> 91.0%`、`+48.5%`；`73.9% -> 90.2%`、`+16.3%`） |
| `TestEvidenceParity` | 3 | §7.1.1、§7.1.2、§7.3.3、§7.3.4 及 3 个快照中的关键数字在 `README.md` 与 `README-CN.md` 中一致出现；全部 9 个随书清单文件、`requirements.txt` 与 3 个 `projects/` 目录在磁盘上存在且被双语 README 完整链接；两份 README 与两份测试文档中的徽章及 `Ran 15 tests` 行与实际发现的 15 项测试一致 |

## 离线测试未覆盖的范围

- **实时 GPU 推理、量化与微调。** 离线测试不执行 CUDA 算子、`flash_attention_2`、vLLM 引擎、ONNX Runtime GenAI 会话或 BiomedParse 模型前向/反向传播。
- **远端下载与外部资产。** 测试不访问 Hugging Face Hub、Burberry 商品图片 URL、Weights & Biases、`microsoft/BiomedParse`、`biomedparse_v2.ckpt` 或 CT-AMOS NIfTI/NPZ 文件。
- **保留未改的源文件已知缺陷。** `7.3.3_biomedparse_2d_key_snippets.py` 与 `7.3.4_finetune_3d_core.py` 省略的导入/变量、`samples/7.3.3_biomedparse_2d_data_layout.txt` / `finetune_2d.py` / 2D 日志之间的样本数与轮次差异、`finetune_3d.py` 与 `visualize_3d.py` 之间的左右肾上腺标签 ID 对调，以及 `projects/BiomedParse-Fine-Tuning/finetune_3d.py` 第 302、329 行未加引号的 f-string 变量名均仅如实记录，未改动原始文件。
