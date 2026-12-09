# Florence-2 零样本视觉任务、DocVQA 全量微调与 LoRA 目标检测

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Florence--2--base--ft%20(0.23B)%20%C2%B7%20large--ft%20(0.77B)-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-H100%20NVL%2094%20GB%20%C2%B7%20A100%2080%20GB-0078D4)](#实现效果)
[![实测日期](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B%E6%97%A5%E6%9C%9F-2024--07--06%20%C2%B7%202024--07--17%20%C2%B7%202025--03--11%20%C2%B7%202025--03--17-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-15%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.MD)

## 目的

计算机视觉团队通常需要为图像描述、目标检测、短语定位和 OCR 分别维护独立模型；碰到领域文档问答或自定义目标类别时，还得另起一套训练管线。本目录是《边缘侧AI小模型训练、优化与部署》（机械工业出版社，2026）[第 4 章（§4.3 与 §4.3.3）](../../Code-of-Book-Edge-AI/Chapter4-Fine-Tuning/README-CN.md#书中代码清单与项目副本)的配套项目，实测微软 **Florence-2**（0.23B 参数的 `Florence-2-base-ft` 与 0.77B 参数的 `Florence-2-large-ft`）在零样本推理、全量微调、LoRA 微调与自定义任务提示词训练上的表现，回答 4 个问题：

1. 仅靠任务提示词，`microsoft/Florence-2-large-ft` 能完成哪些零样本视觉任务？占用多少 GPU 显存？
2. 在 `HuggingFaceM4/DocumentVQA` 上全量微调 1 个 epoch，损失、耗时和 GPU 显存是多少？
3. 在自定义的 2 类目标检测数据集（`box` 和 `wheel`）上用 LoRA（`r=8`）微调 `microsoft/Florence-2-base-ft`，检测精度如何，是否保留零样本检测能力？
4. 全量微调能否在小规模本地 CSV 数据集上教会 `microsoft/Florence-2-large` 一个全新的任务提示词（`<BIRD_OD>`）？

答案在[实现效果](#实现效果)，两种主要训练路径的横向对比在[全量微调与 LoRA 微调对比](#全量微调与-lora-微调对比)。包含全部 16 张截图的原始分步指南保留在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)，Florence-2 论文架构与 FLD-5B 数据集解读在 [`intro.md`](intro.md)，自定义 `<BIRD_OD>` 训练脚本和日志在 [`train-task.md`](train-task.md)，离线校验说明在 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。要复现 Notebook 或运行离线测试，按[操作步骤](#操作步骤)执行。

<img src="images/wx-3114cde0f93a.png" width="900" alt="微软 Florence-2 论文图 2 统一序列到序列架构图：输入图像经 Image Encoder 生成视觉嵌入（visual embeddings），5 个多任务提示词生成文本和位置嵌入（text + location embeddings），两者送入 Transformer Encoders 和 Transformer Decoders，输出文本和位置标记：一段详细描述、矩形框（如 person (0.41, 0.15, 0.63, 0.73) 和 car (0.58, 0.26, 0.89, 0.61)）、一个定位短语、一句区域描述和一个多边形 (0.48, 0.19, 0.48, 0.18, 0.49, 0.17, ...)。">

图里画的是：Florence-2 把所有视觉任务统一到一个图像编码器和一个 Transformer 编码器-解码器上。文本提示词决定输出形态：图像描述和区域描述输出纯文本，矩形框和多边形输出位置标记，图里把它们写成坐标，例如 `person (0.41, 0.15, 0.63, 0.73)`。该图出自微软官方 Florence-2 论文图 2（[arXiv:2311.06242](https://arxiv.org/abs/2311.06242)），更多机制说明见 [`intro.md`](intro.md)；下面几点出自那里的论文正文，图里没有画：图像编码器是 DaViT，所有任务共享同一组权重，坐标量化成 1000 档（`<loc_0>` 到 `<loc_999>`），OCR 用四边形框。

开始之前要知道 4 点：

- **实测日期**：零样本 CV 测试跑在 H100 NVL 上，截至 2024 年 7 月 6 日已跑完（`images/gpu.jpg`）；A100 80 GB 上的 DocVQA 全量微调日期为 2024 年 7 月 17 日（`images/gpu2.jpg`，训练时截取）；[`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb) 跑于 2025 年 3 月 11 日（H100 NVL）；[`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb) 跑于 2025 年 3 月 17 日（A100 80 GB）；[`train-task.md`](train-task.md) 未记录运行日期与 GPU 型号。
- **依赖版本兼容（截至 2025 年 3 月）**：两个 Notebook 在 `transformers<4.50` 下使用 `trust_remote_code=True` 运行，日志均提示 `Florence2LanguageForConditionalGeneration` 未继承 `GenerationMixin`，从 `transformers` v4.50 起 `.generate()` 会失效；`transformers.AdamW` 与 `supervision` 的 `Detections.from_lmm`（`supervision-0.31.0` 移除）同样会触发弃用警告。
- **书中引用文件原样保留**：书中印刷的所有文件名（`Florence_2_Full_Fine_tunning.ipynb`、`Florence2_LoRA_ObjectDetection.ipynb`、`intro.md`、`train-task.md`、`requirements.txt`、`README.MD`）保持不变，其中已知的代码问题记录在[某一步停下来时](#某一步停下来时)（用 `param.is_trainable = False` 而非 `requires_grad`、保存模型后缺少 `import shutil`，以及 `YOUR_ROBOFLOW_API_KEY` 占位符）。
- **数字覆盖范围**：离线测试不依赖 GPU，验证 Notebook JSON、AST 语法、纯函数逻辑和保存的输出一致；DocVQA ANLS 基准准确率、零样本单张推理耗时，以及 H100 全量微调和 A100 LoRA 的训练峰值显存未在原运行中记录。

## 实现效果

按工作的先后顺序，4 个结果：

1. [零样本视觉任务在 H100 NVL 上显存占用不超过 11,217 MiB](#结果-1零样本视觉任务在-h100-nvl-上显存占用不超过-11217-mib)：`microsoft/Florence-2-large-ft`（0.77B）跑通 5 类任务的 9 个提示词，按 float32 估算加载模型需要 3.46 GB，跑完零样本测试后占 11,217 MiB。
2. [DocumentVQA 全量微调在 H100 NVL 与 A100 80 GB 上完成 1 轮训练](#结果-2documentvqa-全量微调在-h100-nvl-与-a100-80-gb-上完成-1-轮训练)：在 `HuggingFaceM4/DocumentVQA` 上训练 1 个 epoch，H100 NVL 耗时 2:42:15（3,947 批，平均训练损失 0.8966，535 批验证损失 0.7106）；A100 80 GB 耗时 2:49:29（1,974 批，平均训练损失 1.8126，268 批验证损失 0.7708，显存 75,763 MiB）。
3. [LoRA 目标检测仅训练 0.7076% 参数，验证集 mAP@50 达 0.95](#结果-3lora-目标检测仅训练-07076-参数验证集-map50-达-095)：在 `microsoft/Florence-2-base-ft` 上只训练 272,733,896 参数中的 1,929,928 个（0.7076%），30 个 epoch 后训练损失从 6.3805 降至 1.4797，验证集达到 0.88 mAP@50:95、0.95 mAP@50、0.93 mAP@75，adapter 文件 7,747,264 字节。
4. [自定义任务提示词 BIRD_OD 在 7 个 epoch 内收敛](#结果-4自定义任务提示词-bird_od-在-7-个-epoch-内收敛)：冻结 `vision_tower` 微调 `microsoft/Florence-2-large`，在 144 个训练批和 35 个验证批上，训练损失从 3.4285 降至 2.1209，验证损失从 2.6094 降至 2.3098。

数据来源：结果 1 与结果 2 中的 A100 80 GB 数据来自 2024 年 7 月的运行记录（[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 与 `images/` 下的 `nvidia-smi` 截图，截图日期为 2024 年 7 月 6 日、17 日和 18 日）；结果 2 中的 H100 NVL 数据来自 2025 年 3 月 11 日 [`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb) 保存的 cell 输出；结果 3 来自 2025 年 3 月 17 日 [`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb) 保存的 cell 输出；结果 4 来自 [`train-task.md`](train-task.md) 中的训练与推理日志。论文架构解读见 [`intro.md`](intro.md)，所有引用数字的离线核验见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：零样本视觉任务在 H100 NVL 上显存占用不超过 11,217 MiB

这组测试截至 2024 年 7 月 6 日跑完，在单卡 `NVIDIA H100 NVL`（驱动 535.183.01、CUDA 12.2，Python 版本未记录）上，以 `max_new_tokens=1024`、`do_sample=False`、`num_beams=3` 测试 `microsoft/Florence-2-large-ft`（0.77B），覆盖 5 类视觉任务的 9 个提示词。按 float32 估算，加载模型需要 3.46 GB（`images/2.png` 是显存估算表，不是 `nvidia-smi` 读数，表里还列出用 Adam 训练需要 13.83 GB）；跑完全部零样本测试后显存占用 11,217 MiB / 95,830 MiB（Python 进程 11,052 MiB，`images/gpu.jpg`）。

| 任务类别 | 测试提示词 | 实测输出摘要（截至 2024 年 7 月 6 日跑完） | 完整示例 |
|---|---|---|---|
| 图像描述 | `<CAPTION>`、`<DETAILED_CAPTION>`、`<MORE_DETAILED_CAPTION>` | `'A bee is sitting on a pink flower.'`（`bee.jpg`）；`'A man in a tuxedo sitting at a piano.'`（`zhou.jpeg`） | [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md#为图片生成-caption) |
| 密集区域描述与区域提议 | `<DENSE_REGION_CAPTION>`、`<REGION_PROPOSAL>` | 输出 `bee.jpg` 与 `zhou.jpeg` 的区域框和短语描述 | [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md#dense-region-caption-与-region_proposa) |
| 短语定位 | `<CAPTION_TO_PHRASE_GROUNDING>` | 在 `car.jpg` 上定位 `"A green car parked in front of a yellow building."`（代码段加载 `microsoft/Florence-2-large`） | [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md#caption-to-phrase-grounding把描述中的短语定位到图中) |
| 目标检测 | `<OD>` | `zhou.jpeg` 检出 4 个目标：`human face`、`person`、`suit`、`tie`；`city.jpg` 检出街景多目标 | [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md#边界框) |
| OCR 与区域 OCR | `<OCR>`、`<OCR_WITH_REGION>` | 识别并框出手写英文信 `letter.jpg` 各行文字（`26th May, 2010Dear Evie...`） | [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md#ocr-测试) |

`zhou.jpeg` 上记录的 `<OD>` 原始输出：

```text
{'<OD>': {'bboxes': [[220.4290008544922, 84.06000518798828, 312.9389953613281, 197.82000732421875], [69.86100006103516, 24.660001754760742, 363.34100341796875, 359.46002197265625], [71.13700103759766, 162.1800079345703, 358.875, 359.46002197265625], [222.34300231933594, 207.54000854492188, 279.76300048828125, 239.94000244140625]], 'labels': ['human face', 'person', 'suit', 'tie']}}
```

<img src="images/zhou1.jpeg" width="900" alt="Florence-2-large-ft 在 zhou.jpeg 上的零样本目标检测结果，4 个红框分别标注 person、human face、suit 和 tie。">

<img src="images/letter1.jpg" width="900" alt="Florence-2-large-ft 在 letter.jpg 上的零样本区域 OCR 结果，彩色多边形框与识别文字覆盖在 2010 年 5 月 26 日的手写英文信纸上。">

局限：原记录未测量单张图片推理延迟；`<OCR>` 在花体手写字上存在少量拼写偏差（如把 `Louvre` 识别为 `Louure`），`<CAPTION>` 把 `Microsoft AI Day` 识别为 `Microsoft Al Day`。

### 结果 2：DocumentVQA 全量微调在 H100 NVL 与 A100 80 GB 上完成 1 轮训练

本项目保存了两次在 `HuggingFaceM4/DocumentVQA` 上全量微调 1 个 epoch 的记录（`AdamW`、`lr=1e-6`、线性学习率衰减、无 warmup）：2025 年 3 月 11 日的主 Notebook 运行（[`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb)）与 2024 年 7 月 17 日的早期指南运行（[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md#微调-florence2)）。

| 运行指标 | 2025 年 3 月 11 日（`Florence_2_Full_Fine_tunning.ipynb`） | 2024 年 7 月 17 日（`docs/EXPLANATION_CN.md`） |
|---|---|---|
| GPU 与 CUDA | 1 × `NVIDIA H100 NVL`（95,830 MiB），驱动 560.35.05，CUDA 12.6 | 1 × `NVIDIA A100 80GB PCIe`（81,920 MiB），驱动 555.42.06，CUDA 12.5（`images/gpu2.jpg`） |
| 代码加载的模型 | `microsoft/Florence-2-large-ft`（模型与处理器一致） | `microsoft/Florence-2-base-ft` 模型 + `Florence-2-large-ft` 处理器（`revision='refs/pr/6'`） |
| 批大小与轮数 | `batch_size=10`，1 个 epoch | `batch_size=20`，1 个 epoch |
| 训练步数与耗时 | 3,947 批，耗时 2:42:15（2.47 s/it） | 1,974 批，耗时 2:49:29（5.15 s/it） |
| 平均训练损失 | 0.8966（`0.8966494457891071`） | 1.8126（`1.8126093233277853`） |
| 验证步数与耗时 | 535 批，耗时 11:39（1.31 s/it） | 268 批，耗时 12:55（2.89 s/it） |
| 平均验证损失 | 0.7106（`0.7105821662417082`） | 0.7708（`0.7707678641178715`） |
| 训练 / 推理显存 | 未记录 | 训练 75,763 MiB、GPU 利用率 100%（`images/gpu2.jpg`）/ 推理 1,993 MiB（`images/infergpu.jpg`） |
| 本地重载推理验证 | `<DocVQA>The component on the far right in the picture.` -> `LLM` | `<DocVQA>What is the stage betweenHidden states and LLM?` -> `64 tokens/image`（`images/arch.jpg`） |

[`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb) 第 6 个 cell 保存的输出（2025 年 3 月 11 日）：

```text
Training Epoch 1/1: 100%|██████████| 3947/3947 [2:42:15<00:00,  2.47s/it]
Average Training Loss: 0.8966494457891071
Validation Epoch 1/1: 100%|██████████| 535/535 [11:39<00:00,  1.31s/it]
0.7105821662417082
Checkpoint saved at /root/models/florence2/checkpoint-epoch-1
Model saved at /root/models/florence2
NameError: name 'shutil' is not defined
```

<img src="images/gpu2.jpg" width="900" alt="2024 年 7 月 17 日在 NVIDIA A100 80GB PCIe 上跑 DocumentVQA 全量微调时的 nvidia-smi 截图：显存 75763 MiB / 81920 MiB，GPU 利用率 100%，功耗 299 W，温度 51 C。">

<img src="images/arch.jpg" width="900" alt="微调后 Florence-2 做 DocVQA 本地推理的截图：图中为最大 980x980 的图像到 Vision encoder 到 Hidden states 到 Modality projection + Pooling 到 64 tokens / image 到 LLM 的架构图，提问 DocVQA What is the stage betweenHidden states and LLM，回答 64 tokens/image。">

局限：两次运行的代码都写了 `param.is_trainable = False` 而非 PyTorch 的 `param.requires_grad = False`，因此 `vision_tower` 权重实际未被冻结；重新加载本地 `/root/models/florence2` 时需要把 `config.vision_config.model_type` 设为 `'davit'`；两次均未计算 DocVQA ANLS 基准分。

### 结果 3：LoRA 目标检测仅训练 0.7076% 参数，验证集 mAP@50 达 0.95

2025 年 3 月 17 日在单卡 `NVIDIA A100 80GB PCIe`（81,920 MiB、驱动 560.35.05、CUDA 12.6）上，[`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb) 用 PEFT LoRA（`r=8`、`lora_alpha=8`、`lora_dropout=0.05`、`use_rslora=True`、`init_lora_weights="gaussian"`，挂载 8 组 `target_modules`：`q_proj`、`o_proj`、`k_proj`、`v_proj`、`linear`、`Conv2d`、`lm_head`、`fc2`）微调 `microsoft/Florence-2-base-ft`（`revision='refs/pr/6'`），数据集为 Roboflow `marcelo-rovai-riila/box-versus-wheel-auto-dataset` 第 5 版（`florence2-od` 格式，2 类：`box` 与 `wheel`）。

| LoRA 运行指标（2025 年 3 月 17 日，`Florence2_LoRA_ObjectDetection.ipynb`） | 实测记录 |
|---|---|
| 可训练参数 / 总参数 | 1,929,928 / 272,733,896（`0.7076%`；旧 README 对比表估算为 `~0.5%`） |
| 训练配置 | `batch_size=2`（68 个训练批、6 个验证批 / 12 张验证图，即 [Roboflow Universe](https://universe.roboflow.com/marcelo-rovai-riila/box-versus-wheel-auto-dataset/dataset/5) 上第 5 版的验证集），30 个 epoch，`lr=5e-6`，`AdamW` |
| 训练耗时 | 每训练 epoch 约 18 秒（循环约 9 分钟）；整本 Notebook 从 14:09:44 到 14:41:25 UTC 共约 32 分钟 |
| 训练损失（Epoch 1 -> Epoch 30） | 6.3805 -> 1.4797（Epoch 25 达到最低 1.4554） |
| 验证损失（Epoch 1 -> 最低 -> Epoch 30） | 4.9283 -> 1.8690（Epoch 16 最低）-> 1.8783 |
| 验证集目标检测精度（`supervision`） | mAP@50:95 = 0.88（`map50_95`），mAP@50 = 0.95（`map50`），mAP@75 = 0.93（`map75`） |
| 保存的 adapter 体积（`/content/florence2-lora/`） | `adapter_model.safetensors` 为 7,747,264 字节（7.4 MiB）；含 tokenizer 整目录 12,848 KiB |
| 微调后泛化与重载推理 | 在 `dog.jpeg` 上仍能检出 2 个训练类别之外的目标：第 32 个 cell 的图上标出 `dog`、`person`、`backpack` 和 `traffic light`（训练前的基础模型在第 13 个 cell 列出 `backpack`、`dog`、`hat`、`person`）；重载 `PeftModel` 在 `/var/3.png` 检出 8 个目标（5 个 `box`、2 个 `wheel`、1 个 `dog`） |

[`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb) 第 27、30、35 个 cell 保存的输出：

```text
trainable params: 1,929,928 || all params: 272,733,896 || trainable%: 0.7076
Training Epoch 1/30: 100%|██████████| 68/68 [00:18<00:00,  3.61it/s]
Average Training Loss: 6.3805049237082985
Average Validation Loss: 4.9282846848169966
...
Training Epoch 30/30: 100%|██████████| 68/68 [00:18<00:00,  3.74it/s]
Average Training Loss: 1.4797345303437288
Average Validation Loss: 1.8783089121182759
map50_95: 0.88
map50: 0.95
map75: 0.93
```

局限：mAP 仅基于第 5 版验证集（[Roboflow Universe](https://universe.roboflow.com/marcelo-rovai-riila/box-versus-wheel-auto-dataset/dataset/5)）中 2 个类别（`box` 和 `wheel`）的 12 张验证图计算，且所有预测框的置信度均设为 `1.0`；LoRA 训练期间的 GPU 峰值显存未记录。

### 结果 4：自定义任务提示词 BIRD_OD 在 7 个 epoch 内收敛

[`train-task.md`](train-task.md) 记录了一个独立的全量微调脚本：在 `microsoft/Florence-2-large` 上用 `param.requires_grad = False` 正确冻结视觉编码器，在本地 CSV 数据集（`/root/BlueJayAnnotation`，`batch_size=1`，每轮 144 个训练批、35 个验证批，`lr=1e-6`，7 个 epoch）上学习全新任务提示词 `<BIRD_OD>`。每轮训练耗时 39 到 40 秒、验证 6 到 7 秒，7 轮合计约 5.5 分钟。

```text
Training Epoch 1/7: 100%|██████████| 144/144 [00:40<00:00,  3.54it/s]
[Epoch 1] Train Loss: 3.4285
[Epoch 1] Val Loss: 2.6094
...
Training Epoch 7/7: 100%|██████████| 144/144 [00:40<00:00,  3.60it/s]
[Epoch 7] Train Loss: 2.1209
[Epoch 7] Val Loss: 2.3098
=== Running inference on: /root/BlueJayAnnotation/valid/BlueJay_1e8b8b6047d34edf.jpeg ===
===== Generated Output =====
</s><s><s><s>Blue Jay <loc 753 557 1237 875></s>
```

用 `load_model_and_processor()`（自动修补 `config.json` 中的 `vision_config.model_type = "davit"`）重载 `./model_checkpoints/epoch_7` 并以 `temperature=0.1` 推理，输出 `</s><s><s><s>Blue Jay <loc 0 547 746 1079></s>`。

局限：[`train-task.md`](train-task.md) 未记录运行日期、GPU 型号、显存占用和量化检测 mAP，本地 `/root/BlueJayAnnotation` 数据集也未随本仓库分发。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步） | 本机，只用 CPU | 不到 1 秒：2026 年 12 月 8 日运行，15 项测试用时 0.272 s | 不产生 Azure 费用 |
| 零样本视觉推理，9 个提示词（第 2 步），截至 2024 年 7 月 6 日跑完 | 1 × `NVIDIA H100 NVL`（95,830 MiB），主机名 `h100vm`（`images/gpu.jpg`） | 未记录 | 未记录 VM 规格，因此没有目录价 |
| DocumentVQA 全量微调 1 个 epoch，2025 年 3 月 11 日（第 3 步） | 1 × `NVIDIA H100 NVL`（95,830 MiB） | 2:53:54：训练 2:42:15（3,947 批），验证 11:39（535 批）；数据集下载和第 7 个 cell 的推理验证没有计时 | 未记录 VM 规格，因此没有目录价 |
| DocumentVQA 全量微调 1 个 epoch，2024 年 7 月 17 日 | 1 × `NVIDIA A100 80GB PCIe`（81,920 MiB），主机名 `xinyu2a100vm`（`images/gpu2.jpg`） | 3:02:24：训练 2:49:29（1,974 批），验证 12:55（268 批） | 未记录 VM 规格，因此没有目录价 |
| 2024 年 7 月 17 日检查点的推理验证 | 同一台 A100 80GB PCIe 主机（`images/infergpu.jpg`，2024 年 7 月 18 日） | 3.3 s：加载检查点、回答一个问题并画出图片的 Notebook cell 用时（`images/arch.jpg`） | 未记录 VM 规格，因此没有目录价 |
| LoRA 目标检测微调 30 个 epoch、mAP 评估和保存 adapter，2025 年 3 月 17 日（第 4 步） | 1 × `NVIDIA A100 80GB PCIe`（81,920 MiB） | 每个训练 epoch 17 到 18 s，30 个训练进度条合计 530 s（约 9 分钟）；从第一个 cell（14:09:44）到 `date` cell（14:41:25 UTC）共 31:41，约 32 分钟 | 未记录 VM 规格，因此没有目录价 |
| 自定义 `<BIRD_OD>` 微调 7 个 epoch（第 5 步） | 未记录 GPU | 每个 epoch 训练 39 到 40 s、验证 6 到 7 s；7 个 epoch 约 5.5 分钟 | 未记录 GPU 和 VM 规格，因此没有目录价 |

数据来源：2024 年的耗时取自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md#微调-florence2) 训练日志里的进度条，以及 [`images/arch.jpg`](images/arch.jpg) 里显示的 cell 用时；2024 年的主机和 GPU 取自 `nvidia-smi` 截图 [`images/gpu.jpg`](images/gpu.jpg)、[`images/gpu2.jpg`](images/gpu2.jpg) 和 [`images/infergpu.jpg`](images/infergpu.jpg)。2025 年的耗时取自 [`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb)（第 6 个 cell）和 [`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb)（第 2、30、39 个 cell）保存的输出，`<BIRD_OD>` 的耗时取自 [`train-task.md`](train-task.md) 的日志。所有行都没有目录价：本项目记录了 GPU 型号和主机名，没有记录 Azure VM 规格和区域，所以无法套用 Azure Retail Prices API 的价格（Linux 按需付费，2026 年 12 月 8 日读取）。这些耗时不含数据集和模型下载、保存检查点、VM 空闲时间、存储和网络。

## 全量微调与 LoRA 微调对比

下表保留 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md#两种微调方法对比) 中的对照结构，并将可训练参数比例更新为 PEFT 实测输出（`0.7076%`）。

| 对比维度 | 全量微调（`Florence_2_Full_Fine_tunning.ipynb`） | LoRA 微调（`Florence2_LoRA_ObjectDetection.ipynb`） |
|---|---|---|
| Notebook | [`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb) | [`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb) |
| 任务 | 文档 VQA（`<DocVQA>`） | 目标检测（`<OD>`） |
| 数据集 | `HuggingFaceM4/DocumentVQA`（`batch_size=10` 下 3,947 训练批 / 535 验证批） | Roboflow `box-versus-wheel-auto-dataset` v5（`batch_size=2` 下 68 训练批 / 6 验证批） |
| 基础模型 | `microsoft/Florence-2-large-ft`（0.77B；2024 年 7 月 17 日代码段用了 `base-ft` 模型） | `microsoft/Florence-2-base-ft`（0.23B，`revision='refs/pr/6'`） |
| 可训练参数 | 全部参数（因 `is_trainable` 拼写未冻结 `vision_tower`） | 1,929,928 / 272,733,896（`0.7076%`；旧表估算 `~0.5%`） |
| 显存与权重产物 | A100 80 GB 实测 75,763 MiB（保存完整模型权重） | 训练峰值显存未记录；`adapter_model.safetensors` 为 7,747,264 字节（7.4 MiB） |
| 训练耗时 | H100 NVL 1 轮 2:42:15 / A100 80 GB 1 轮 2:49:29 | A100 80 GB 30 轮循环约 9 分钟（含可视化共约 32 分钟） |

## 操作步骤

按下面步骤先在本地跑通离线测试，再在 CUDA GPU 上复现零样本推理或微调。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取代码并运行离线测试 | `git clone`（sparse），`python -m unittest discover -s tests` | 1 分钟 |
| 2 | GPU 主机或本地 CUDA 环境 | 安装依赖并按 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 跑零样本 CV 代码 | `pip install -r requirements.txt` 与 `pip install timm einops flash_attn` | 未记录 |
| 3 | GPU 主机（H100 NVL 或 A100 80 GB） | 运行 DocumentVQA 全量微调 | `jupyter notebook Florence_2_Full_Fine_tunning.ipynb` | 约 3 小时（H100 NVL 2:54；A100 80 GB 3:02） |
| 4 | GPU 主机或 Colab（实测 A100 80 GB） | 运行 LoRA 目标检测微调与 mAP 评估 | `jupyter notebook Florence2_LoRA_ObjectDetection.ipynb` | 约 32 分钟（2025 年 3 月 17 日实测） |
| 5 | GPU 主机（可选） | 运行 [`train-task.md`](train-task.md) 中的自定义 `<BIRD_OD>` 微调脚本 | 将 `train-task.md` 中的 Train Code 保存为 `train_bird_od.py` 并运行 `python train_bird_od.py` | 约 5.5 分钟（7 个 epoch） |

第 1 步的离线测试在 2026 年 12 月 8 日实测不到 1 秒，第 3 到 5 步的时间取自保存的运行记录（见[耗时与费用](#耗时与费用)）；第 1 步写的 1 分钟包含克隆代码，是估计，不是实测。

前置条件：

- **硬件**：第 1 步仅需 CPU；第 2 至第 5 步需要 NVIDIA CUDA GPU。实测机器为 `NVIDIA H100 NVL`（94 GB；2024 年 7 月为 CUDA 12.2，2025 年 3 月为 CUDA 12.6）与 `NVIDIA A100 80GB PCIe`（80 GB；2024 年 7 月为 CUDA 12.5，2025 年 3 月为 CUDA 12.6）。
- **Python 与依赖包**：实测环境为 Python 3.10（2024 年 7 月 17 日）与 Python 3.12（2025 年 3 月 11 日）。核心依赖列在 [`requirements.txt`](requirements.txt)（`IPython`、`Pillow`、`datasets`、`matplotlib`、`numpy`、`peft`、`roboflow`、`supervision`、`torch`、`tqdm`、`transformers`）；Florence-2 远端代码和 LoRA 第 7 个 cell 还需要 `timm`、`einops` 和 `flash_attn`。因 Florence-2 远端代码未继承 `GenerationMixin`，需锁定 `transformers<4.50`。
- **账号与密钥**：第 3 步从 Hugging Face 下载 `HuggingFaceM4/DocumentVQA`；第 4 步需要 [Hugging Face Token](https://huggingface.co/settings/tokens)（`HF_TOKEN`）和 [Roboflow API Key](https://app.roboflow.com/settings/api)（`ROBOFLOW_API_KEY`）以下载 `box-versus-wheel-auto-dataset` v5。
- **本地图片与数据路径**：运行前按本机路径替换代码里的硬编码路径（`/root/zhou.jpeg`、`/root/4.jpg`、`/root/letter.jpg`、`/home/david/1.png`、`/home/david/2.jpg`、`/var/3.png`、`/root/BlueJayAnnotation`）。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/Florence-2
cd Multimodal-Models/Florence-2

python -m unittest discover -s tests -v
```

最后一条命令不需要 GPU、网络或第三方依赖，结束输出如下：

```text
Ran 15 tests in <n>s

OK
```

### 2. 运行零样本视觉推理

安装依赖后，按 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md#加载模型) 执行模型加载和各提示词测试：

```bash
pip install -r requirements.txt
pip install "transformers<4.50" timm einops flash_attn
```

加载 `microsoft/Florence-2-large-ft` 并对 `images/bee.jpg` 调用 `run_example("<CAPTION>", image1)`，预期输出：

```text
{'<CAPTION>': 'A bee is sitting on a pink flower.'}
```

### 3. 运行 DocumentVQA 全量微调

在 Jupyter 中打开 [`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb)：

```bash
jupyter notebook Florence_2_Full_Fine_tunning.ipynb
```

运行第 6 个 cell 前，建议补上 `import shutil` 并准备 `dependencies` 目录，或注释掉末尾的 `shutil.copytree(...)`；若希望真正冻结视觉编码器，请把第 3 个 cell 的 `param.is_trainable = False` 改为 `param.requires_grad = False`。第 7 个 cell 需把 `/home/david/1.png` 替换为本地图片路径。2025 年 3 月 11 日在 H100 NVL 上，第 6 个 cell 输出如下：

```text
Average Training Loss: 0.8966494457891071
0.7105821662417082
Checkpoint saved at /root/models/florence2/checkpoint-epoch-1
Model saved at /root/models/florence2
```

### 4. 运行 LoRA 目标检测微调

在 Jupyter 或 Google Colab 中打开 [`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb)：

```bash
jupyter notebook Florence2_LoRA_ObjectDetection.ipynb
```

把第 20 个 cell 中的 `YOUR_ROBOFLOW_API_KEY` 替换为真实 Roboflow API Key（按需配置 `HF_TOKEN`），把第 40 个 cell 中的 `IMAGE_PATH = "/var/3.png"` 改为本机测试图片路径，再顺序运行全部 cell。2025 年 3 月 17 日在 A100 80 GB 上，第 27 与第 35 个 cell 输出如下：

```text
trainable params: 1,929,928 || all params: 272,733,896 || trainable%: 0.7076
map50_95: 0.88
map50: 0.95
map75: 0.93
```

### 5. 运行自定义任务提示词微调

按 `/root/BlueJayAnnotation/{train,valid}/metadata.csv` 格式准备本地数据（2 列：图片文件名与包含 `[x1, y1, w, h]` `bboxes` 和 `labels` 的 Python 字典字符串），再运行 [`train-task.md`](train-task.md) 中的 Train Code 与 Inference code。在 144 个训练样本和 35 个验证样本上跑 7 个 epoch 的预期损失变化如下：

```text
[Epoch 1] Train Loss: 3.4285
[Epoch 1] Val Loss: 2.6094
[Epoch 7] Train Loss: 2.1209
[Epoch 7] Val Loss: 2.3098
```

### 某一步停下来时

| 看到的问题 | 处理方式 |
|---|---|
| `transformers>=4.50` 下提示 `Florence2LanguageForConditionalGeneration ... doesn't directly inherit from GenerationMixin` 或报错 `AttributeError: ... has no attribute 'generate'` | 锁定安装 `transformers<4.50`（例如 `pip install "transformers<4.50"`）再运行 2025 年 3 月版远端模型代码 |
| `Florence_2_Full_Fine_tunning.ipynb` 第 6 个 cell 末尾报 `NameError: name 'shutil' is not defined` | 模型检查点已保存到 `/root/models/florence2`；只有在存在本地 `dependencies/` 目录需要复制时才需补 `import shutil` |
| 重新加载本地全量微调检查点时视觉配置报错 | 在 `AutoModelForCausalLM.from_pretrained(...)` 前设置 `config.vision_config.model_type = 'davit'`（见全量微调第 7 个 cell 与 [`train-task.md`](train-task.md) 的 `load_model_and_processor`） |
| LoRA 第 20 个 cell 报 Roboflow 鉴权或下载失败 | 将 `ROBOFLOW_API_KEY = "YOUR_ROBOFLOW_API_KEY"` 替换为 [Roboflow Settings](https://app.roboflow.com/settings/api) 中的真实密钥 |
| `supervision>=0.31.0` 中 `Detections.from_lmm` 已弃用或被移除 | 按 LoRA 第 27、40 个 cell 的写法改用 `sv.Detections.from_vlm(vlm="florence_2", ...)` |
| `ImportError: cannot import name 'AdamW' from 'transformers'` 或 `AdamW` 弃用警告 | 改为从 `torch.optim` 导入 `AdamW`（`from torch.optim import AdamW`） |
| `FileNotFoundError: Image file ... not found.` 或 `Error: 图像路径不存在 -> /var/3.png` | 将 `IMAGE_PATH` 或 `local_image_path` 改为本机实际存在的图片路径（例如 `images/3.png` 或 `images/zhou.jpeg`） |
| `ValueError: CSV 文件 ... 格式不正确` 或 `FileNotFoundError: 配置文件 ... 不存在`（`train-task.md`） | 检查 `metadata.csv` 至少有 2 列（文件名与标注字典），且 `MODEL_PATH` 目录下存在 `config.json` |
| LoRA 第 27 个 cell 打印 `Failed to render model response:` 或出现 `TOKENIZERS_PARALLELISM` fork 警告 | 给 `BoxAnnotator`/`LabelAnnotator` 传入 `color_lookup=sv.ColorLookup.INDEX`（见第 27 个 cell），并设置 `os.environ["TOKENIZERS_PARALLELISM"] = "false"` |

