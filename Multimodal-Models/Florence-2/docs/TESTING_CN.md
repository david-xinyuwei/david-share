# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.MD)

本页说明本项目的离线检查验证了什么、怎么运行、每个测试类断言了哪些内容，以及哪些项没有被测试覆盖。

## 检查项一览

| 检查项 | 命令 | 运行条件 | 证明了什么 | 不证明什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 两个 `.ipynb` 均为合法 JSON；所有代码 cell（注释掉 `!`/`%` Jupyter magic 行后）及 `train-task.md` 中的两段 Python 代码都通过 `ast.parse` 语法检查；README 引用的每一项损失、步数、可训练参数量、mAP、adapter 体积和推理输出均与保存的 Notebook 输出、`train-task.md` 和 `docs/EXPLANATION_CN.md` 一致；`annotation_to_od_style` 能把 `[x1, y1, w, h]` 转为 `<loc ...>` 字符串；所有书中引用的文件名和本地图片均存在 | Hugging Face 或 Roboflow 下载正常、当前版本依赖下 GPU 训练能收敛，或 `transformers>=4.50` 下能加载模型并调用 `.generate()` |
| 全量微调 Notebook | 在 Jupyter 中运行 `Florence_2_Full_Fine_tunning.ipynb` | 1 块 CUDA GPU（实测 H100 NVL 94 GB 与 A100 80 GB）、Hugging Face 访问、`transformers<4.50` | `microsoft/Florence-2-large-ft` 在 `HuggingFaceM4/DocumentVQA` 上完成 1 个 epoch 训练，并在修补 `vision_config.model_type = 'davit'` 后重新加载 `/root/models/florence2` 完成 DocVQA 推理 | DocVQA ANLS 基准准确率（Notebook 中未计算） |
| LoRA 目标检测 Notebook | 在 Jupyter 或 Colab 中运行 `Florence2_LoRA_ObjectDetection.ipynb` | 1 块 CUDA GPU（实测 A100 80 GB）、Hugging Face Token、Roboflow API Key、`transformers<4.50` | `microsoft/Florence-2-base-ft` 挂接 LoRA（`r=8`，`0.7076%` 可训练参数）在 `box-versus-wheel-auto-dataset` v5 上训练 30 个 epoch，通过 `supervision` 计算验证集 mAP，并通过 `PeftModel` 重新加载推理 | 第 5 版的 12 张验证图（[Roboflow Universe](https://universe.roboflow.com/marcelo-rovai-riila/box-versus-wheel-auto-dataset/dataset/5)）之外或其他自定义类别的泛化表现 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

全部 15 项测试不发网络请求、不下载权重、不需要 GPU 或第三方依赖。

| 测试类 | 测试数 | 断言内容 |
|---|---|---|
| `TestNotebookStructureAndSyntax` | 4 | `Florence_2_Full_Fine_tunning.ipynb` 含 8 个 cell（7 个代码 cell），`Florence2_LoRA_ObjectDetection.ipynb` 含 41 个 cell（27 个代码 cell）并包含关键符号；两个 Notebook 的全部代码 cell 在屏蔽 `!`/`%` magic 行后均通过 `ast.parse`；`train-task.md` 中的两段 Python 代码均通过 `ast.parse` |
| `TestSavedOutputsAndEvidenceParity` | 5 | `Florence_2_Full_Fine_tunning.ipynb` 保存的输出包含 2025 年 3 月 11 日 H100 NVL 的 `nvidia-smi` 记录、3,947 步训练（`2:42:15`，损失 `0.8966`）、535 步验证（`11:39`，损失 `0.7106`）、保存后发生的 `shutil` `NameError` 以及 `Answer: LLM`；`Florence2_LoRA_ObjectDetection.ipynb` 保存的输出包含 2025 年 3 月 17 日 A100 80 GB 记录、`1,929,928 / 272,733,896 = 0.7076%` 可训练参数（代码复算核验）、全部 30 个 epoch 的训练与验证损失（每轮 `68/68` 和 `6/6` 批）、`map50_95: 0.88` / `map50: 0.95` / `map75: 0.93`、`adapter_model.safetensors`（`7,747,264` 字节）及重载后的 8 个检测结果（5 个 `box`、2 个 `wheel`、1 个 `dog`）；`train-task.md` 包含全部 7 个 `<BIRD_OD>` epoch（`144/144` 训练步、`35/35` 验证步，训练损失 `3.4285` 降至 `2.1209`，验证损失 `2.6094` 降至 `2.3098`）；`docs/EXPLANATION.md` 与 `docs/EXPLANATION_CN.md` 完整保留 2024 年 7 月 17 日 A100 80 GB 运行日志（`1974/1974`、`1.8126`、`0.7708`）与零样本输出 |
| `TestPureLogicHelpers` | 3 | 通过 `ast` 从 `train-task.md` 提取的 `annotation_to_od_style` 能把 `[x1, y1, w, h]` 转为 `<loc x1 y1 x2 y2>`，标签不足时回退 `"object"`，空框或非法输入返回 `"no_bbox"`；LoRA Notebook 第 23 个 cell 保存的 5 行 `annotations.jsonl` 均为合法 JSON，`prefix == "<OD>"`，且 1000-bin 量化坐标落在 `[0, 999]`（`x1 < x2`、`y1 < y2`）；两处全量微调重载代码均包含 `vision_config.model_type = 'davit'` 修补逻辑 |
| `TestBookReferencedFilesAndAssets` | 3 | 书中引用的精确文件名（大写 `README.MD`、`README-CN.md`、两个 `.ipynb`、`intro.md`、`train-task.md`、`requirements.txt`）以及 `docs/` 下各文档均存在且非空；`intro.md` 包含论文配图（`images/wx-*.png`）和关键项（`232`、`771`、`FLD-5B`、`DaViT`），`requirements.txt` 包含核心依赖包；`README.MD` 与 `README-CN.md` 引用的每一张本地图片均存在且非空 |

## 未测试范围

- **在线下载与 GPU 实跑**：离线测试不执行 Notebook，不验证 Hugging Face Hub 可达性、Roboflow API 鉴权、`flash_attn` 编译或实时 GPU 显存占用。
- **新版依赖兼容性**：两个 Notebook 运行在 `transformers<4.50` 环境下，保存的日志中已提示 `Florence2LanguageForConditionalGeneration` 未继承 `GenerationMixin`（`transformers` v4.50 起 `.generate()` 会失效）；对 `transformers>=4.50` 或移除 `Detections.from_lmm` 的 `supervision>=0.31.0` 未做兼容验证。
- **原运行未记录的指标**：零样本单张推理耗时、DocVQA ANLS 准确率、H100 全量微调和 A100 LoRA 训练峰值显存，以及 `train-task.md` 的运行日期、GPU 型号和检测 mAP 在原始运行中未记录，无法离线核验。
