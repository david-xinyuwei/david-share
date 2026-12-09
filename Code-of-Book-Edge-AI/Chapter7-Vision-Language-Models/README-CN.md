# 第 7 章 边缘端视觉语言模型与计算机视觉应用

[![随书配套](https://img.shields.io/badge/%E9%9A%8F%E4%B9%A6%E9%85%8D%E5%A5%97-%E7%AC%AC7%E7%AB%A0%20%C2%B7%20%E6%9C%BA%E6%A2%B0%E5%B7%A5%E4%B8%9A%E5%87%BA%E7%89%88%E7%A4%BE%202026-0078D4)](../README-CN.md)
[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Phi--3.5--vision%20%C2%B7%20Qwen2--VL%20%C2%B7%20BiomedParse%20v2-0078D4)](#实现效果)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-A100%2080GB%20%C2%B7%20H100%2094GB%20%C2%B7%20A10%2024GB-0078D4)](#实现效果)
[![入库日期](https://img.shields.io/badge/%E5%85%A5%E5%BA%93%E6%97%A5%E6%9C%9F-2026--09--18-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-15%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

在边缘端 GPU 上部署视觉语言模型（VLM）与像素级医学图像分割模型，常会碰到三类现实瓶颈：4-bit 量化可能损伤字符级 OCR 字段精度；未经微调的基座 VLM 难以准确输出垂直领域的商品规格与价格；医学分割模型一旦输入像素范围或器官提示词偏离预训练分布，掩码就会大面积失效。本目录是[《边缘侧AI小模型训练、优化与部署》](../README-CN.md)（*Edge-Side AI: Training, Optimizing and Deploying Small Models*，机械工业出版社，2026，[MIT 许可证](../../LICENSE)）第 7 章《边缘端视觉语言模型与计算机视觉应用》的配套目录，收录 9 个随书文件（5 个 Python 脚本、1 个 JSON 真值文件、1 个提示词文件及 `samples/` 下 2 个样例文件）、[`requirements.txt`](requirements.txt)（9 个依赖包）以及 `projects/` 下 3 个完整项目副本。这些代码与副本记录回答 4 个问题：

1. 在第 7.1.1 节定义的 13 字段美国护照 OCR 任务上，5 个开源 VLM 与 3 种推理框架（Hugging Face Transformers、vLLM、ONNX Runtime GenAI）在准确率、耗时与显存占用上表现如何？
2. 第 7.1.2 节如何下载 Burberry 商品图像数据集并配置 `microsoft/Phi-3.5-vision-instruct` 微调，随书副本记录了怎样的推理验证结果？
3. 第 7.3.3 节如何配置 2D BiomedParse v2（`371M` 参数）CT 器官分割微调（0–255 像素范围、文件名提示词与 Dice Loss），在 NVIDIA A10 24 GB 上微调前后的 Dice 分数变化是多少？
4. 第 7.3.4 节如何将 3D NIfTI 体积数据转换为 NPZ 并执行 3D 肾上腺体微调，微调前后的 Dice 分数是多少？

4 个问题的核验结果见[实现效果](#实现效果)，印刷版章节对照表与差异说明见[书中代码清单与项目副本](#书中代码清单与项目副本)，复现命令见[操作步骤](#操作步骤)，离线测试覆盖范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

开始之前要知道 4 点：

- **日期与版本状态（截至 2026-09-18）。** 本章目录首次入库日期为 2026-09-18（3 个项目副本头部均标注 `2026-09`）。原实验记录时间分别为 2024 年 6 月（2024-06-24 至 2024-06-28 的 Phi-3-Vision 多框架测试，vLLM `v0.5.0.post1`、CUDA `12.2` / `12.5`）、2024 年 12 月（NVIDIA A10 24 GB 上的 BiomedParse v2 微调）与 2026 年 1 月（A100 80 GB 上的 5 模型护照 OCR 对比）。Azure 区域、完整微调墙钟时长及 Burberry 实验具体日期未记录。[`requirements.txt`](requirements.txt) 列出 9 个未锁版本的包（`torch`、`transformers`、`datasets`、`pandas`、`requests`、`pillow`、`wandb`、`numpy`、`nibabel`）。
- **硬件与离线边界。** 书中实验运行在 Azure GPU 虚拟机上：`NC40ads_H100_v5`（NVIDIA H100 NVL 94 GB）、NVIDIA A100 80 GB PCIe 与 `Standard_NV36ads_A10_v5`（NVIDIA A10 24 GB）。本机运行 15 项离线单元测试仅需 Python 3 标准库，不需要 GPU、网络或 Hugging Face 账号。
- **外部数据与代码片段前提。** 样本图像（`images/usa-passport.jpg`）、`biomedparse_v2.ckpt`（`4.4 GB`）及 CT-AMOS 的 NIfTI/NPZ 数据未随本目录打包，`projects/` 内图片指向原仓库外部 URL。[`7.3.3_biomedparse_2d_key_snippets.py`](7.3.3_biomedparse_2d_key_snippets.py) 为关键代码片段（省略了 `np`、`torch`、`img`、`fname`）；[`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) 在模块顶层直接调用 `prepare_3d_data(...)` 读取 `ct_volume.nii.gz`；[`7.3.4_finetune_3d_core.py`](7.3.4_finetune_3d_core.py) 调用定义于 [`7.3.3_biomedparse_2d_key_snippets.py`](7.3.3_biomedparse_2d_key_snippets.py) 的 `dice_loss`。
- **源文件中保持未改的已知差异。** 4 处原始文件细节保持原样，此处如实记录：（1）[`samples/7.3.3_biomedparse_2d_data_layout.txt`](samples/7.3.3_biomedparse_2d_data_layout.txt) 注释写 18 张训练图 / 6 张测试图，[`projects/BiomedParse-Fine-Tuning/finetune_2d.py`](projects/BiomedParse-Fine-Tuning/finetune_2d.py) 设 `NUM_EPOCHS = 100`，而 [`projects/BiomedParse-Fine-Tuning/README.md`](projects/BiomedParse-Fine-Tuning/README.md) 中保存的 2D 日志打印 `Train: 72, Test: 18` 与 `30` 轮；（2）[`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) 写入 NPZ 键 `image`/`label`/`prompts`（`1` = 左、`2` = 右），而 [`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py) 读取 CT-AMOS 键 `imgs`/`gts`/`text_prompts`（`11` = 右、`12` = 左），[`projects/BiomedParse-Fine-Tuning/visualize_3d.py`](projects/BiomedParse-Fine-Tuning/visualize_3d.py) 则将 `11` 映射为左、`12` 映射为右；（3）[`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py) 第 318 与 348 行包含未加引号的 f-string 占位名（`{Organ}`、`{Before}`、`{After}`、`{Improve}`、`{Average}`），打印末尾汇总时会抛出 `NameError`；（4）`projects/Phi3-vision-Inference-on-Edge/scripts/` 下 4 个脚本的 Prompt 要求抽取 9 或 10 个字段，而非 [`7.1.1_passport_ocr_prompt.txt`](7.1.1_passport_ocr_prompt.txt) 中的全部 13 个字段。

## 实现效果

按工作的先后顺序，4 个结果：

1. [第 7.1.1 节 5 个 VLM 与 3 种推理框架的护照 OCR 对比](#结果-1第-711-节-5-个-vlm-与-3-种推理框架的护照-ocr-对比)：在 13 字段美国护照任务上（2026 年 1 月，A100 80 GB），仅 `Qwen2-VL-7B FP16` 达到 13/13（100%，显存 `15.49 GB`，耗时 `32.94 s`）；`Qwen2-VL-7B-AWQ` 将耗时降至 `1.27 s`、显存降至 `6.49 GB`，但准确率降为 11/13（85%）且姓氏误拼为 `USAGUPTA`；2024 年 6 月在 H100 NVL 94 GB 上，vLLM `v0.5.0.post1` 运行 Phi-3-Vision 需 `2.96 s`（显存 `22 GB`），对比 Hugging Face FP16 为 `8.5 s`。
2. [第 7.1.2 节 Phi-3.5-vision Burberry 商品微调配置与验证](#结果-2第-712-节-phi-35-vision-burberry-商品微调配置与验证)：下载 `DBQ/Burberry.Product.prices.United.States`，按 `Product: {title}, Category: {category3_code}, Full Price: {full_price}` 组织语料，并在 H100 NVL 94 GB 上以 `float16`、`flash_attention_2`、`AdamW` `lr=5e-5`、`gradient_accumulation_steps=64`、`eval_steps=150`、90% / 10% 划分、`max_length=512` 与 1 轮训练配置微调 `microsoft/Phi-3.5-vision-instruct`；在电商球鞋图验证中准确输出 6.5 码价格 `$115.00` 及完整商品名称。
3. [第 7.3.3 节 BiomedParse 2D CT 器官分割微调](#结果-3第-733-节-biomedparse-2d-ct-器官分割微调)：保持 0–255 `float32` 像素范围、保留完整器官提示词（`"left kidney"`），并于 2024 年 12 月在 NVIDIA A10 24 GB 上微调 BiomedParse v2（`371M` 参数、`batch_size=1`、`lr=1e-5`、Dice Loss），6 张 CT 测试切片平均 Dice 从 `42.5%` 升至 `91.0%`（`+48.5%`，单张范围 `68.7%` 至 `97.7%`）。
4. [第 7.3.4 节 BiomedParse 3D 肾上腺体数据转换与微调](#结果-4第-734-节-biomedparse-3d-肾上腺体数据转换与微调)：将 NIfTI 转为压缩 NPZ，并于 2024 年 12 月在 NVIDIA A10 24 GB 上冻结主干对 30 层切片（`[1, 30, 512, 512]`，左肾上腺 `1247` 体素、右肾上腺 `892` 体素）微调 100 轮（`lr=1e-5`），平均 Dice 从 `73.9%` 升至 `90.2%`（`+16.3%`：左 `70.8%` -> `87.7%`，右 `76.9%` -> `92.6%`）。

数据来源：所有随书配置、Prompt 模板与 13 字段真值来自 2026-09-18 入库的 9 个随书文件，并由 [`tests/test_offline.py`](tests/test_offline.py) 完成离线核验（详见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）；实测数字与保存的运行日志来自 3 个项目副本：[`projects/Phi3-vision-Inference-on-Edge/`](projects/Phi3-vision-Inference-on-Edge/)（含 2024 年 6 月 `Phi3-vision-Inference-on-Edge.ipynb` 与 2026 年 1 月 5 模型对比）、[`projects/Phi3-vision-Fine-tuning/`](projects/Phi3-vision-Fine-tuning/) 与 [`projects/BiomedParse-Fine-Tuning/`](projects/BiomedParse-Fine-Tuning/)（2024 年 12 月）。

### 结果 1：第 7.1.1 节 5 个 VLM 与 3 种推理框架的护照 OCR 对比

[`7.1.1_passport_ocr_prompt.txt`](7.1.1_passport_ocr_prompt.txt) 要求以 JSON 格式抽取 13 个美国护照字段，对应 [`7.1.1_passport_ground_truth.json`](7.1.1_passport_ground_truth.json) 真值（`Type: "P"`、`Code: "USA"`、`Passport_No: "31195855"`、`Surname: "GUPTA"`、`Given_Names: "RAHUL RAM"`、`Date_of_birth: "22 JAN 1974"`、`Endorsements: "SEE PAGE 51"`）。2026 年 1 月在 NVIDIA A100 80 GB 上（每模型以 `do_sample=False` 连续运行 3 次均一致），护照底部机读码 `P<USAGUPTA<<RAHUL<RAM<<<` 导致 4-bit 量化与较小模型出现国家码前缀混淆：

| 模型（2026-01，A100 80 GB） | 参数量 | 量化方式 | 峰值显存 | 延迟（s） | 字段准确率（共 13 项） | 姓氏输出 | 观测现象 |
|---|---:|---|---:|---:|---|---|---|
| Qwen2-VL-7B FP16 | 7B | 无 | 15.49 GB | 32.94 | 13/13 (100%) | `GUPTA` | 唯一 100% 准确 |
| Qwen2-VL-7B-AWQ (vLLM) | 7B | 4-bit AWQ | 6.49 GB | 1.27 | 11/13 (85%) | `USAGUPTA` | 显存降 58%、提速 26x，混入 MRZ 国家码 |
| Qwen2-VL-2B | 2B | 无 | ~5 GB | 6.36 | 11/13 (85%) | `RAM` | 姓氏与名字混淆 |
| Phi-4-multimodal | 5.6B | 无 | ~12 GB | 11.34 | 11/13 (85%) | `USAGUPTA` | MRZ 解析错误 |
| Phi-3-Vision | 4.2B | 无 | ~8 GB | ~8 | 11/13 (85%) | `GUPTA` | 格式问题 |

更早的 2024 年 6 月测试（[`projects/Phi3-vision-Inference-on-Edge/README.MD`](projects/Phi3-vision-Inference-on-Edge/README.MD) 与 `Phi3-vision-Inference-on-Edge.ipynb`）对比了 `microsoft/Phi-3-vision-128k-instruct` 在不同推理框架下的表现：在 A100 80 GB（驱动 `535.54.03`，CUDA `12.2`）上，Hugging Face FP16 约 `13 s`（显存接近 `12 GB`；Notebook 第 9 单元在 `600x805` 护照图上实测 `8.58 s`），bitsandbytes INT4 约 `17 s`（显存 `6 GB`）。在 Azure `NC40ads_H100_v5`（H100 NVL 94 GB，驱动 `555.42.02`，CUDA `12.5`）上，Hugging Face FP16 需 `8.5 s`，vLLM `v0.5.0.post1` 需 `2.96 s`（显存 `22 GB`、权重 `7.7732 GB`、输出速率 `109.73 toks/s`），ONNX Runtime GenAI（`1phi3v.py -m cuda-fp16`，`nvcc 11.0.194`）约 `4 s`（显存 `11 GB`）但字段抽取不全。在非护照图测试中，交通场景描述耗时 `4.56 s`（Notebook 第 11 单元记录 `4.67 s`），而中文身份证 OCR（第 7 单元，`9.62 s`）的姓名与住址不准确。

`projects/Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb` 第 13 单元原文摘录（2024 年 6 月 27 日）：

```text
INFO 06-27 01:51:56 llm_engine.py:164] Initializing an LLM engine (v0.5.0.post1) with config: model='microsoft/Phi-3-vision-128k-instruct', ... dtype=torch.bfloat16, max_seq_len=4096
INFO 06-27 01:51:58 model_runner.py:224] Loading model weights took 7.7732 GB
Processed prompts: 100%|██████████| 1/1 [00:02<00:00,  2.94s/it, est. speed input: 737.22 toks/s, output: 109.73 toks/s]
Inference time: 2.96 seconds
```

局限：该基准仅基于单张美国护照样本图像；由于 `do_sample=False`，每模型 3 次重复输出完全一致，说明错误具有确定性而非随机采样波动。

### 结果 2：第 7.1.2 节 Phi-3.5-vision Burberry 商品微调配置与验证

第 7.1.2 节通过 [`7.1.2_burberry_download_dataset.py`](7.1.2_burberry_download_dataset.py) 拉取 Hugging Face 数据集 `DBQ/Burberry.Product.prices.United.States`（保存至 `./data/burberry_dataset/images/{product_code}.jpg` 并生成 `./data/burberry_dataset/burberry_dataset.csv`），再通过 [`7.1.2_phi35_vision_train_config.py`](7.1.2_phi35_vision_train_config.py) 与 [`projects/Phi3-vision-Fine-tuning/README.MD`](projects/Phi3-vision-Fine-tuning/README.MD) 配置 `microsoft/Phi-3.5-vision-instruct` 全流程微调：

| 配置项（§7.1.2） | 随书清单配置值 | 完整项目副本脚本（`projects/Phi3-vision-Fine-tuning/README.MD`） |
|---|---|---|
| 基座模型与硬件 | `microsoft/Phi-3.5-vision-instruct`、`device_map="cuda"`、`torch.float16`、`flash_attention_2` | Azure `NC40ads_H100_v5`（NVIDIA H100 NVL 94 GB）、`torch_dtype="auto"`、`trust_remote_code=True` |
| 优化与监控参数 | `AdamW`、`lr=5e-5`、`gradient_accumulation_steps=64`、`eval_steps=150`、`wandb` 项目 `davidwei-phi35-v` | `torch.manual_seed(3)`、90% 训练 / 10% 验证、`max_length=512`、`batch_size=1`、`num_epochs=1`、每次记录 10 张验证图（`336x336`） |
| 检查点与推理 | — | 最佳权重存至 `/root/phi35v-saved_models/best_model`（需 `wget` 补齐 3 个处理器文件）；推理用 `max_new_tokens=500`、`do_sample=False` |

[`samples/7.1.2_phi3_vision_training_sample_format.txt`](samples/7.1.2_phi3_vision_training_sample_format.txt) 训练语料格式原文：

```text
<|user|>\n<|image_1|>What is shown in this image?<|end|><|assistant|>\n
Product: {title}, Category: {category3_code}, Full Price: {full_price}<|end|>
```

[`projects/Phi3-vision-Fine-tuning/README.MD`](projects/Phi3-vision-Fine-tuning/README.MD) 记录：微调前基座 `Phi-3-v` 与 `Phi-3.5-v` 对 `"1.what is the price in 6.5? 2.What is the good?"` 均回答错误；微调后对包含电商图文信息的商品图（`/root/5.jpg`）返回：

```text
Predicted Text: 1. The price for size 6.5 is $115.00. 2. The good is Nike Dunk Low DD1503-101 Women's White Black Leather Sneaker Shoes Size 9 PRO43.
```

局限：该副本只给出了定性验证输出并链接至原仓库的 Weights & Biases 截图，未记录总样本行数、具体训练/验证损失数值、精确实验日期与总训练耗时。

### 结果 3：第 7.3.3 节 BiomedParse 2D CT 器官分割微调

[`7.3.3_biomedparse_2d_key_snippets.py`](7.3.3_biomedparse_2d_key_snippets.py) 与 [`samples/7.3.3_biomedparse_2d_data_layout.txt`](samples/7.3.3_biomedparse_2d_data_layout.txt) 总结了微调 `microsoft/BiomedParse` v2（`371M` 参数、`biomedparse_v2.ckpt` `4.4 GB`）的 3 个关键前提：像素保持 `0–255`（`np.float32`，不可除以 `255.0`）；从文件名保留完整器官提示词（`slice025_left_kidney.png` -> `"left kidney"`）；使用 `batch_size=1`、`AdamW`（`lr=1e-5`、`weight_decay=0.01`）、`CosineAnnealingLR` 与 `dice_loss`。2024 年 12 月在 Azure `Standard_NV36ads_A10_v5`（NVIDIA A10 24 GB）上，[`projects/BiomedParse-Fine-Tuning/README.md`](projects/BiomedParse-Fine-Tuning/README.md) 记录了 6 张测试切片结果：

| CT 测试切片（2024-12，A10 24 GB） | 文本提示词 | 真值像素数 | 预测像素数 | 微调前（Dice） | 微调后（Dice） |
|---|---|---:|---:|---:|---:|
| `slice025` | `left kidney` | 2,174 | 2,117 | 34.9% | 97.7% (+62.8%) |
| `slice025` | `right kidney` | 1,763 | 1,786 | 47.6% | 97.5% (+50.0%) |
| `slice030` | `left kidney` | 2,079 | 2,012 | 41.7% | 95.9% (+54.2%) |
| `slice030` | `liver` | 1,299 | 1,423 | 53.2% | 92.0% (+38.8%) |
| `slice030` | `right kidney` | 2,902 | 2,834 | 39.8% | 94.2% (+54.4%) |
| `slice035` | `left kidney` | 2,897 | 2,156 | 37.9% | 68.7% (+30.8%) |
| 平均（6 张切片） | — | — | — | 42.5% | 91.0% (+48.5%) |

[`projects/BiomedParse-Fine-Tuning/README.md`](projects/BiomedParse-Fine-Tuning/README.md) 训练日志原文摘录：

```text
[1/4] Loading model...
   Loaded 1050/1050 params
[2/4] Loading data...
   Train: 72, Test: 18
   Sample input range: 0 - 255   ← Critical: NO normalization!
[3/4] Evaluating ORIGINAL model...
   Original Dice: 42.5%
[4/4] Training for 30 epochs...
Epoch   1: Loss=0.7854
Epoch  30: Loss=0.1359, Dice=91.0%
DONE! Original: 42.5% -> Best: 91.0%
Improvement: +48.5%
```

局限：保存的训练日志打印 `Train: 72, Test: 18` 与 `30` 轮，而 [`samples/7.3.3_biomedparse_2d_data_layout.txt`](samples/7.3.3_biomedparse_2d_data_layout.txt) 注释写 18 张训练图 / 6 张测试图，[`projects/BiomedParse-Fine-Tuning/finetune_2d.py`](projects/BiomedParse-Fine-Tuning/finetune_2d.py) 设 `NUM_EPOCHS = 100`。训练耗时未记录。

### 结果 4：第 7.3.4 节 BiomedParse 3D 肾上腺体数据转换与微调

[`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) 用 `nibabel` 读取 NIfTI 体积与标注，将像素缩放到 `0–255`（`np.uint8`）并输出压缩 NPZ（`image`、`label`、`prompts=['left adrenal gland', 'right adrenal gland']`）。[`7.3.4_finetune_3d_core.py`](7.3.4_finetune_3d_core.py) 展示了 100 轮逐器官逐切片训练循环（`AdamW`、`lr=1e-5`，保存至 `output/finetune_3d/final.pth`）。[`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py) 冻结主干网络并打补丁启用 `forward_eval_with_grad`（`slice_batch_size=2`），在 `CT_AMOS_amos_0018.npz` 第 `15:45` 层切片（`torch.Size([1, 30, 512, 512])`，`0–255`）上于 2024 年 12 月在 NVIDIA A10 24 GB 训练 100 轮：

| 3D 目标器官（2024-12，A10 24 GB） | 真值体素数 | 微调前（Dice） | 微调后（Dice） | Dice 变化 |
|---|---:|---:|---:|---:|
| 左肾上腺（Left adrenal gland） | 1247 | 70.8% | 87.7% | +16.9% |
| 右肾上腺（Right adrenal gland） | 892 | 76.9% | 92.6% | +15.7% |
| 平均（2 个器官） | — | 73.9% | 90.2% | +16.3% |

[`projects/BiomedParse-Fine-Tuning/README.md`](projects/BiomedParse-Fine-Tuning/README.md) 训练日志原文摘录：

```text
[2/4] Loading data...
   Input shape: torch.Size([1, 30, 512, 512]), range: 0-255
   Left adrenal: 1247 voxels
   Right adrenal: 892 voxels
[3/4] Evaluating ORIGINAL model...
   Left Adrenal: 70.8%
   Right Adrenal: 76.9%
   Average: 73.9%
[4/4] Training for 100 epochs...
Epoch  10: Loss=0.4521, Dice=75.6%
Epoch 100: Loss=0.0745, Dice=90.2%  -> New best!
DONE! Original: 73.9% -> Best: 90.2%
Improvement: +16.3%
```

局限：该 3D 实验在同一份 30 层体积数据（`CT_AMOS_amos_0018.npz`，切片 `15:45`）上完成微调与评估；[`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) 与 [`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py) 使用的 NPZ 键名与标签 ID 不同；[`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py) 第 318 与 348 行的 `{Organ}`、`{Before}`、`{After}`、`{Improve}` 与 `{Average}` 未加引号。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| §7.1.1 副本，2024 年 6 月：用 Hugging Face 运行 `microsoft/Phi-3-vision-128k-instruct`，识别 1 张护照、1 张中文身份证和 1 张交通场景图 | 副本所写的 Azure “NC A100 GPU VM”，1 块 `NVIDIA A100 80GB PCIe`（驱动 535.54.03，CUDA 12.2）；VM 规格未记录 | FP16 每张图：护照 8.58 秒，身份证 9.62 秒，交通场景图 4.67 秒（Notebook 第 9、7、11 单元）；页面写明 FP16 每张护照约 13 秒，bitsandbytes INT4 约 17 秒；模型加载没有计时 | 无价格：VM 规格未记录 |
| §7.1.1 副本，2024 年 6 月：同一模型分别用 Hugging Face FP16、vLLM `v0.5.0.post1` 和 ONNX Runtime GenAI 识别护照 | Azure `NC40ads_H100_v5`（NVIDIA H100 NVL 94 GB，主机 `h100vm`） | Hugging Face FP16 8.5 秒；vLLM 推理 2.96 秒，之前引擎启动 13 秒（日志 01:51:56 至 01:52:09，其中 CUDA Graph 捕获 9 秒）；ONNX Runtime GenAI 约 4 秒；模型下载和 vLLM 源码编译没有计时 | 8.5 秒为 0.02 美元，vLLM 含启动的 15.96 秒为 0.03 美元，4 秒为 0.01 美元，按每小时 6.98 美元计（East US；区域未记录） |
| §7.1.1 基准测试，2026 年 1 月：5 个 VLM 识别 13 字段护照，每个运行 3 次 | `NVIDIA A100 80GB GPU`；VM 规格未记录 | 每张图 1.27 秒（`Qwen2-VL-7B-AWQ`，vLLM）至 32.94 秒（`Qwen2-VL-7B FP16`），是各脚本打印的 3 次平均值；模型加载和整个基准测试没有计时 | 无价格：VM 规格未记录 |
| §7.1.2 数据准备：下载 `DBQ/Burberry.Product.prices.United.States` 的商品图片并生成 CSV | 副本所用的 Azure GPU 虚拟机 `NC40ads_H100_v5`（NVIDIA H100 NVL 94 GB） | 未记录 | 每小时 6.98 美元（East US；区域未记录） |
| §7.1.2 在 Burberry 数据上微调 `microsoft/Phi-3.5-vision-instruct`，1 个 Epoch | Azure `NC40ads_H100_v5`（NVIDIA H100 NVL 94 GB） | 未记录 | 每小时 6.98 美元（East US；区域未记录） |
| §7.1.2 推理测试：微调前测基座 `Phi-3-v` 与 `Phi-3.5-v`，微调后用 `/root/5.jpg` 测微调后的模型 | Azure `NC40ads_H100_v5`（NVIDIA H100 NVL 94 GB） | 未记录 | 每小时 6.98 美元（East US；区域未记录） |
| §7.3.3 与 §7.3.4 数据准备：2D CT 切片存为 PNG，文件名带器官名；3D 用 [`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) 把 NIfTI 转成 NPZ | 未记录 | 未记录 | 无价格：VM 规格未记录 |
| §7.3.3 BiomedParse v2 2D 微调，保存的日志共 30 个 Epoch，含 6 张切片的测试评估，2024 年 12 月 | Azure `Standard_NV36ads_A10_v5`（NVIDIA A10 24 GB） | 未记录 | 每小时 3.20 美元（East US；区域未记录） |
| §7.3.4 BiomedParse 3D 肾上腺微调，100 个 Epoch，2024 年 12 月 | Azure `Standard_NV36ads_A10_v5`（NVIDIA A10 24 GB） | 未记录 | 每小时 3.20 美元（East US；区域未记录） |
| 离线测试（第 1 步） | 本机；实测环境为 Windows、Python 3.13.17 | 不到 1 秒：`Ran 15 tests in 0.059s`，墙钟时间 0.22 秒 | 无 Azure 费用 |

数据来源：A100 上的耗时是 [`Phi3-vision-Inference-on-Edge.ipynb`](projects/Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb) 第 9、7、11 单元的输出，该 Notebook 第 0 单元用 `nvidia-smi` 列出了这块 A100；vLLM 的推理和启动耗时取自它第 13 单元的日志。“约 13 秒”“约 17 秒”、H100 上的其他耗时、`NC40ads_H100_v5` 规格和 2026 年 1 月的延迟都写在 [`projects/Phi3-vision-Inference-on-Edge/README.MD`](projects/Phi3-vision-Inference-on-Edge/README.MD) 中；`projects/Phi3-vision-Inference-on-Edge/scripts/` 下的每个脚本都计时 3 次并打印平均值。Burberry 各阶段所用的虚拟机写在 [`projects/Phi3-vision-Fine-tuning/README.MD`](projects/Phi3-vision-Fine-tuning/README.MD) 中，BiomedParse 实验所用的虚拟机写在 [`projects/BiomedParse-Fine-Tuning/README.md`](projects/BiomedParse-Fine-Tuning/README.md) 中；这两页都没有写耗时，Burberry 的训练截图在本目录之外。离线测试的耗时是 2026 年 12 月 8 日运行第 1 步命令时测得的。价格是 Azure Retail Prices API 的目录价（Linux 按需付费，2026 年 12 月 8 日读取）；各页都没有写区域，因此按 East US 的价格计算。表中不含模型、检查点和数据集下载、vLLM 源码编译、存储、网络和虚拟机空闲时间，本目录没有记录这些。

## 书中代码清单与项目副本

全部 9 个随书代码、数据与样例文件保留印刷版路径：

| 章节 | 文件 | 说明 |
|---|---|---|
| 7.1.1 | [`7.1.1_passport_ocr_prompt.txt`](7.1.1_passport_ocr_prompt.txt) | 护照 OCR 的 JSON 提取 Prompt（13 个字段） |
| 7.1.1 | [`7.1.1_passport_ground_truth.json`](7.1.1_passport_ground_truth.json) | 护照样本 Ground Truth（13 个字段） |
| 7.1.2 | [`7.1.2_burberry_download_dataset.py`](7.1.2_burberry_download_dataset.py) | 下载 Burberry 商品图片并生成 CSV |
| 7.1.2 | [`samples/7.1.2_phi3_vision_training_sample_format.txt`](samples/7.1.2_phi3_vision_training_sample_format.txt) | Phi-3-Vision 训练语料格式 |
| 7.1.2 | [`7.1.2_phi35_vision_train_config.py`](7.1.2_phi35_vision_train_config.py) | Phi-3.5-vision 微调核心配置 |
| 7.3.3 | [`samples/7.3.3_biomedparse_2d_data_layout.txt`](samples/7.3.3_biomedparse_2d_data_layout.txt) | “文件名即提示词”的 2D 数据目录结构 |
| 7.3.3 | [`7.3.3_biomedparse_2d_key_snippets.py`](7.3.3_biomedparse_2d_key_snippets.py) | 2D 微调的三个关键细节（0–255 输入、提示词提取、Dice Loss） |
| 7.3.4 | [`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) | NIfTI → NPZ 数据转换 |
| 7.3.4 | [`7.3.4_finetune_3d_core.py`](7.3.4_finetune_3d_core.py) | 3D 微调主流程（逐切片训练） |

第 7 章引用的 3 个完整 `david-share` 项目副本（保存于 `projects/`，快照日期 `2026-09`；图片链接指向原目录）：

| 目录 | 对应章节 | 内容 | 原始位置 |
|---|---|---|---|
| [`projects/Phi3-vision-Inference-on-Edge/`](projects/Phi3-vision-Inference-on-Edge/) | §7.1.1 | 护照 OCR 多 VLM 与多框架推理对比脚本及 Notebook | [`Multimodal-Models/Phi3-vision-Inference-on-Edge`](https://github.com/david-xinyuwei/david-share/tree/master/Multimodal-Models/Phi3-vision-Fine-tuning/Phi3-vision-Inference-on-Edge) |
| [`projects/Phi3-vision-Fine-tuning/`](projects/Phi3-vision-Fine-tuning/) | §7.1.2 | Phi-3.5-vision Burberry 商品识别微调说明与代码 | [`Multimodal-Models/Phi3-vision-Fine-tuning`](https://github.com/david-xinyuwei/david-share/tree/master/Multimodal-Models/Phi3-vision-Fine-tuning) |
| [`projects/BiomedParse-Fine-Tuning/`](projects/BiomedParse-Fine-Tuning/) | §7.3 | BiomedParse 2D/3D 微调与可视化脚本 | [`Multimodal-Models/BiomedParse-Fine-Tuning`](https://github.com/david-xinyuwei/david-share/tree/master/Multimodal-Models/MedImageParse/BiomedParse-Fine-Tuning) |

与印刷版的差异说明：

- §7.1.2 [`7.1.2_burberry_download_dataset.py`](7.1.2_burberry_download_dataset.py)：补充 `import pandas as pd` 与输出目录创建（`os.makedirs("./data/burberry_dataset/images", exist_ok=True)`）。

## 操作步骤

以下步骤先在本机运行离线单元测试，再在 GPU 主机上执行护照 OCR、Burberry 微调与 BiomedParse 2D/3D 微调流程。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本章目录并运行 15 项离线单元测试 | `git clone`、`python -m unittest discover -s tests -v` | 数秒 |
| 2 | NVIDIA GPU 虚拟机 | 安装依赖并运行 §7.1.1 护照 OCR 脚本 | `pip install -r requirements.txt`、`python projects/Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b.py <passport.jpg>` | 单图 `1.27 s` 至 `32.94 s`（3 次均值）；安装用时未记录 |
| 3 | NVIDIA GPU 虚拟机 | 下载 §7.1.2 Burberry 数据集并准备 Phi-3.5-vision 微调 | `python 7.1.2_burberry_download_dataset.py` | 未记录 |
| 4 | NVIDIA GPU 虚拟机（书中用的是 A10 24 GB） | 克隆 `microsoft/BiomedParse` 并运行 §7.3 2D/3D 微调 | `python finetune_2d.py`、`python finetune_3d.py` | 未记录 |

前提条件：

- **离线检查（第 1 步）。** 仅需 Python 3 标准库，不需要 GPU、网络或 Hugging Face 账号。
- **护照 OCR 推理（第 2 步）。** NVIDIA GPU（`Qwen2-VL-2B` 约 `5 GB` 显存、`Qwen2-VL-7B-AWQ` `6.49 GB`、`Qwen2-VL-7B FP16` `15.49 GB`；书中基准使用 A100 80 GB 与 H100 NVL 94 GB）、`qwen-vl-utils` / `accelerate`（AWQ 需 `vllm`，`1phi3v.py` 需 `onnxruntime_genai`）及本地护照测试图路径。
- **Burberry 微调（第 3 步）。** NVIDIA GPU 虚拟机（书中采用 Azure `NC40ads_H100_v5`，H100 NVL 94 GB）、`flash-attn`、可访问 Hugging Face Hub 的 `DBQ/Burberry.Product.prices.United.States` 与 `microsoft/Phi-3.5-vision-instruct`，以及 Weights & Biases（`wandb`）登录凭据。
- **BiomedParse 2D/3D 微调（第 4 步）。** NVIDIA GPU（书中采用 Azure `Standard_NV36ads_A10_v5`，A10 24 GB；最低显存未记录）、已克隆的 [microsoft/BiomedParse](https://github.com/microsoft/BiomedParse)、`biomedparse_v2.ckpt`（`4.4 GB`）、`hydra` / `matplotlib`（见 [`projects/BiomedParse-Fine-Tuning/requirements.txt`](projects/BiomedParse-Fine-Tuning/requirements.txt)）及准备好的 CT-AMOS 2D PNG 或 3D NPZ 数据。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models
cd Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models
python -m unittest discover -s tests -v
```

最后一条命令不需要 GPU 或网络，结束输出为：

```text
Ran 15 tests in <n>s

OK
```

### 2. 安装依赖并运行第 7.1.1 节护照 OCR

```bash
pip install -r requirements.txt
pip install transformers torch accelerate qwen-vl-utils pillow
python projects/Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b.py images/usa-passport.jpg
```

如需对照 [`projects/Phi3-vision-Inference-on-Edge/README.MD`](projects/Phi3-vision-Inference-on-Edge/README.MD) 中的其他模型，传入本地护照图路径运行 `test_qwen2vl_7b_awq.py`（需 `pip install vllm`）、`test_qwen2vl_2b.py`、`test_phi4mm.py` 或 `python3 projects/Phi3-vision-Inference-on-Edge/1phi3v.py -m cuda-fp16`。各对比脚本会连续执行 3 次并打印平均耗时、峰值显存与一致性结论（3 次输出一致显示 `Consistent`）。

### 3. 下载 Burberry 数据集并运行第 7.1.2 节微调

```bash
python 7.1.2_burberry_download_dataset.py
```

命令会生成 `./data/burberry_dataset/images/*.jpg` 与 `./data/burberry_dataset/burberry_dataset.csv`。围绕 [`7.1.2_phi35_vision_train_config.py`](7.1.2_phi35_vision_train_config.py) 的完整训练与推理循环见 [`projects/Phi3-vision-Fine-tuning/README.MD`](projects/Phi3-vision-Fine-tuning/README.MD)；推理前先往保存的模型目录补齐 3 个处理器文件：

```bash
cd /root/phi35v-saved_models/best_model
wget https://huggingface.co/microsoft/Phi-3-vision-128k-instruct/resolve/main/preprocessor_config.json
wget https://huggingface.co/microsoft/Phi-3-vision-128k-instruct/resolve/main/processing_phi3_v.py
wget https://huggingface.co/microsoft/Phi-3-vision-128k-instruct/resolve/main/image_processing_phi3_v.py
```

### 4. 运行第 7.3 节 BiomedParse 2D 与 3D 微调

```bash
git clone https://github.com/microsoft/BiomedParse.git
cd BiomedParse
# 将 biomedparse_v2.ckpt (4.4GB) 放到 BiomedParse 根目录，复制 finetune_2d.py / finetune_3d.py，
# 并按本机 CT-AMOS 数据路径修改 SAVE_DIR、data_root、IMG_PATH 与 GT_PATH。
python finetune_2d.py
python finetune_3d.py
```

在 2024 年 12 月的 A10 24 GB 实验中，2D 训练输出 `DONE! Original: 42.5% -> Best: 91.0%`，3D 训练输出 `Epoch 100: Loss=0.0745, Dice=90.2% -> New best!`。训练完成后可运行 `visualize_2d.py` 或 `visualize_3d.py` 生成微调前后对比图。

### 某一步停下来时

| 报错或现象 | 处理方法 |
|---|---|
| `1phi3v.py` 报 `FileNotFoundError: Image file not found: <path>`，或 `scripts/test_*.py` 找不到 `images/usa-passport.jpg` | 通过命令行参数传入本地实际存在的护照图片路径（本快照未打包 `images/usa-passport.jpg`） |
| `Qwen2-VL-7B-AWQ` 或 `Phi-4-multimodal` 将姓氏误输出为 `"USAGUPTA"` | 改用 `Qwen2-VL-7B FP16`（唯一 13/13 模型），或使用 [`projects/Phi3-vision-Inference-on-Edge/README.MD`](projects/Phi3-vision-Inference-on-Edge/README.MD) 中的 `fix_mrz_country_code` 去掉 MRZ 国家码前缀 |
| vLLM FP8 量化报警告 `` `nvidia-ammo` package is now deprecated and renamed as `nvidia-modelopt` `` | 按警告改用 `nvidia-modelopt`（TensorRT Model Optimizer） |
| [`7.1.2_burberry_download_dataset.py`](7.1.2_burberry_download_dataset.py) 出现 `Failed to download <image_url>` 或 HTTP 错误 | 参考 [`projects/Phi3-vision-Fine-tuning/README.MD`](projects/Phi3-vision-Fine-tuning/README.MD) 中的 `download_image` 异常捕获逻辑跳过失效链接 |
| 加载 `/root/phi35v-saved_models/best_model` 时报 `Error loading model or processor` | 按第 3 步补齐 `preprocessor_config.json`、`processing_phi3_v.py` 与 `image_processing_phi3_v.py` |
| 直接运行 [`7.3.3_biomedparse_2d_key_snippets.py`](7.3.3_biomedparse_2d_key_snippets.py) 或 [`7.3.4_finetune_3d_core.py`](7.3.4_finetune_3d_core.py) 报 `NameError` | 这两个根目录文件为章节关键片段（`dice_loss` 定义于 `7.3.3_biomedparse_2d_key_snippets.py`）；请改用完整脚本 [`projects/BiomedParse-Fine-Tuning/finetune_2d.py`](projects/BiomedParse-Fine-Tuning/finetune_2d.py) 与 [`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py) |
| 运行 [`7.3.4_prepare_3d_data.py`](7.3.4_prepare_3d_data.py) 报找不到 `ct_volume.nii.gz` | 将文件末尾示例调用的 `ct_volume.nii.gz` 与 `adrenal_label.nii.gz` 替换为本机 NIfTI 路径 |
| BiomedParse 2D 输出空白或错误掩码 | 保持像素值在 `0–255`（`img.astype(np.float32)`），不要除以 `255.0` |
| 提示词为 `"left kidney"` 时 BiomedParse 2D 同时分割左右双肾 | 用 `" ".join(base.split("_")[1:])` 提取完整器官名，不要只取 `fname.split("_")[-1]` |
| 第二次加载 BiomedParse 报 `GlobalHydra is already initialized` | 重新调用 `initialize(config_path="configs/model", ...)` 前先执行 `GlobalHydra.instance().clear()` |
| 报 `ValueError: Batch size > 1 is not supported.` 或混杂提示词下 2D 掩码不稳定 | 在 2D `DataLoader` 与 3D 输入中保持 `batch_size=1` |
| 报 `Warning: Fine-tuned model not found at output/finetune_2d/biomedparse_2d_correct_best.pt`（或 `output/finetune_3d/biomedparse_3d_adrenal_best.pt`） | 先运行 `finetune_2d.py` / `finetune_3d.py`，或在 `visualize_2d.py` / `visualize_3d.py` 中更新 `ft_path` |
| [`projects/BiomedParse-Fine-Tuning/finetune_3d.py`](projects/BiomedParse-Fine-Tuning/finetune_3d.py) 末尾（第 318、348 行）报 `NameError: name 'Organ' is not defined` | 最佳权重在打印汇总前已保存；如需打印表头，可在个人运行副本中为 `'Organ'`、`'Before'`、`'After'`、`'Improve'` 与 `'Average'` 加上引号 |

