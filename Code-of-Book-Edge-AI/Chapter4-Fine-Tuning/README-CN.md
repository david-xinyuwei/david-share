# 第4章 边缘端模型的微调

[![随书配套](https://img.shields.io/badge/%E9%9A%8F%E4%B9%A6%E9%85%8D%E5%A5%97-%E7%AC%AC4%E7%AB%A0%20%C2%B7%20%E6%9C%BA%E6%A2%B0%E5%B7%A5%E4%B8%9A%E5%87%BA%E7%89%88%E7%A4%BE%202026-0078D4)](../README-CN.md)
[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Phi--3.5%20%C2%B7%20Phi--4%20%C2%B7%20Florence--2-0078D4)](#实现效果)
[![微调方式](https://img.shields.io/badge/%E5%BE%AE%E8%B0%83%E6%96%B9%E5%BC%8F-LoRA%20%C2%B7%20QLoRA%20%C2%B7%20Full%20Fine--Tuning-0078D4)](#实现效果)
[![入库日期](https://img.shields.io/badge/%E5%85%A5%E5%BA%93%E6%97%A5%E6%9C%9F-2026--09--18-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-13%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

微调边缘端小语言模型或视觉语言模型时，只要批大小、学习率调度、结束标记（EOS）或 LoRA 目标模块配置不当，训练就容易显存溢出、不收敛或输出格式错乱。本目录是[《边缘侧AI小模型训练、优化与部署》](../README-CN.md)（*Edge-Side AI: Training, Optimizing and Deploying Small Models*，机械工业出版社，2026）第 4 章《边缘端模型的微调》的配套代码、公式、样本与项目副本，收录 15 个随书清单文件（7 个 Python 脚本、`notes/` 下 1 个公式文件与 `samples/` 下 7 个样本文件）、[`requirements.txt`](requirements.txt) 以及 `projects/` 下 2 个完整项目副本。这些代码与保存的实测日志回答 4 个问题：

1. 第 4.1 节如何估算全局批大小与总训练时间，并配置 `TrainingArguments` 与 `LoraConfig`？
2. 第 4.2 节如何演进 `microsoft/Phi-3.5-mini-instruct` 的代码生成样本与 EOS 格式，[`projects/Phi-Model-Family/`](projects/Phi-Model-Family/) 记录了怎样的显存与吞吐实测结果？
3. 第 4.3.3 节用 LoRA 微调 `microsoft/Florence-2-base-ft` 做自定义 `box` / `wheel` 目标检测时，实测的可训练参数占比、30 轮损失曲线、mAP 指标与适配器体积分别是多少？
4. 在 [`projects/Florence-2/`](projects/Florence-2/) 中，对 `HuggingFaceM4/DocumentVQA` 与自定义 `BlueJay` 目标检测执行全参数微调时，耗时和损失收敛表现如何？

核验结果见[实现效果](#实现效果)，印刷版章节对照表与差异说明见[书中代码清单与项目副本](#书中代码清单与项目副本)，复现命令见[操作步骤](#操作步骤)，离线测试覆盖范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

<img src="projects/Florence-2/images/wx-3114cde0f93a.png" width="900" alt="Florence-2 论文 Figure 2：输入照片经 Image Encoder 变成视觉嵌入，多任务提示变成文本与位置嵌入，两者一起经过 Transformer Encoders 和 Transformer Decoders，输出的文本与位置 token 给出图像描述、目标框、短语定位、区域描述和区域多边形。">

图里画的是微软 Florence-2 论文（[arXiv:2311.06242](https://arxiv.org/abs/2311.06242)）的 Figure 2，这是官方原图，[`projects/Florence-2/intro.md`](projects/Florence-2/intro.md) 也收录了这张图。图像经过图像编码器（论文中是 DaViT）变成视觉嵌入；“Locate the objects in the image.”这类任务提示变成文本与位置嵌入；Transformer 编码器和解码器把两者转成文本与位置 token。右侧是这些 token 解码出的结果：详细描述、带标签的目标框、短语定位、区域描述和区域多边形。本章在结果 3 用 `<OD>` 提示词微调 Florence-2，在结果 4 用 `<DocVQA>` 提示词微调。

开始之前要知道 4 点：

- **日期与依赖版本（截至 2026 年 9 月 18 日）。** 本章目录首次入库日期为 2026-09-18（副本标注 2026-09）。`projects/Florence-2/` 中保存的全参数微调实测运行于 2025 年 3 月 11 日（`NVIDIA H100 NVL`），LoRA 目标检测实测运行于 2025 年 3 月 17 日（`NVIDIA A100 80GB PCIe`）；第 4.1 节、第 4.2 节与 `projects/Phi-Model-Family/` 的精确运行日期和 Azure 区域未记录。[`requirements.txt`](requirements.txt) 列出 9 个未锁版本的包。
- **旧版清单中的接口变更。** [`4.1.2_training_arguments_full_example.py`](4.1.2_training_arguments_full_example.py) 与 [`4.1_training_arguments_snippets.py`](4.1_training_arguments_snippets.py) 中的 `evaluation_strategy="steps"` 在较新版 `transformers` 中已更名为 `eval_strategy`；`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb` 第 12、16、32、34 单元仍调用已弃用的 `sv.Detections.from_lmm`（随书推理脚本 [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) 已改用 `sv.Detections.from_vlm(vlm="florence_2", ...)`）。
- **硬件与离线边界。** 书中 GPU 实验在 Azure NVIDIA A100 80 GB 与 H100 NVL 虚拟机上完成，即 [`Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) 第 2 单元和 [`Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb) 第 1 单元中 `nvidia-smi` 打印的 GPU。本机运行 13 项离线测试仅需 Python 3 标准库，无需 GPU、网络、Hugging Face 或 Roboflow 账号。
- **私有路径与 Notebook 作用域依赖。** [`4.2.7_phi35_dataset_formatting.py`](4.2.7_phi35_dataset_formatting.py) 引用了私有路径 `/home/david/Phi3.5_20241031_1question.csv`，[`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) 引用了 `/content/florence2-lora` 与 `/var/3.png`，[`4.3.3_florence2_lora_train.py`](4.3.3_florence2_lora_train.py) 依赖 [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) 中创建的 `train_loader`、`val_loader`、`peft_model`、`processor` 和 `render_inference_results`。

## 实现效果

按工作的先后顺序，4 个结果：

1. [第 4.1 节超参数估算公式与配置模板](#结果-1第-41-节超参数估算公式与配置模板)：`notes/` 中的 3 条公式与 3 个脚本定义了含 18 项参数的 `TrainingArguments` 模板（单卡等效批大小 8，即 `4 * 2`、`adamw_8bit`、`1e-4`、3 epochs）、5 段参数片段（`warmup_steps=500`、`save_total_limit=3`）以及注入 7 个注意力与 MLP 投影矩阵的 `LoraConfig`（`r=16`、`lora_alpha=16`）。
2. [第 4.2 节 Phi-3.5 样本格式化与 Phi 系列副本实测](#结果-2第-42-节-phi-35-样本格式化与-phi-系列副本实测)：4 个样例文件与 1 个格式化脚本为 `microsoft/Phi-3.5-mini-instruct` 配置 4 个对话特殊标记（EOS 为 `<|endoftext|>`）；在 [`projects/Phi-Model-Family/`](projects/Phi-Model-Family/) 中，单卡 H100 用 QLoRA 微调 41.9B 参数 `Phi-3.5-MoE-instruct` 占用 52,565 MiB / 95,830 MiB 显存，4-bit AutoRound GPTQ 量化的 `Phi-4`（14B）在 vLLM 中权重占 8.51 GiB，7 条提示批量推理耗时 4.4306 秒、总计 1,152 tokens（260.01 tokens/s）。
3. [第 4.3.3 节 Florence-2 LoRA 目标检测微调实测](#结果-3第-433-节-florence-2-lora-目标检测微调实测)：2025 年 3 月 17 日在单卡 `NVIDIA A100 80GB PCIe` 上，LoRA（`r=8`、`lora_alpha=8`、8 类目标模块）仅训练 `microsoft/Florence-2-base-ft` 272,733,896 参数中的 1,929,928 个（0.7076%），在 `box-versus-wheel-auto-dataset` v5 上训练 30 轮后，平均训练损失从 6.3805 降至 1.4797，验证损失从 4.9283 降至 1.8690（第 30 轮 1.8783），验证集达到 `map50_95` 0.88、`map50` 0.95、`map75` 0.93，`adapter_model.safetensors` 为 7,747,264 字节（`7.39 MiB`）。
4. [Florence-2 副本全参数微调对照实测](#结果-4florence-2-副本全参数微调对照实测)：2025 年 3 月 11 日在单卡 `NVIDIA H100 NVL` 上，`Florence-2-large-ft` 在 `DocumentVQA` 全参数微调 1 轮（`batch_size=10`，3,947 训练步）耗时 2 小时 42 分 15 秒，训练损失 0.8966、验证损失 0.7106；`Florence-2-base-ft` 记录（`batch_size=20`，1,974 步）耗时 2 小时 49 分 29 秒，损失 1.8126 / 0.7708；自定义 `BlueJay` 7 轮检测微调（`Florence-2-large`，每轮 144 步）将训练损失从 3.4285 降至 2.1209（验证损失 2.6094 降至 2.3098）。

数据来源：结果 1 与 §4.2.7 格式化行为来自对 2026-09-18 入库的 15 个随书文件的静态解析与离线隔离校验（由 [`tests/test_offline.py`](tests/test_offline.py) 覆盖，细节见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）；结果 2 的显存与 vLLM 实测来自 [`projects/Phi-Model-Family/readme.md`](projects/Phi-Model-Family/readme.md) 与 [`projects/Phi-Model-Family/images/wx-c70a2cccdf05.webp`](projects/Phi-Model-Family/images/wx-c70a2cccdf05.webp)；结果 3 来自 2025 年 3 月 17 日运行保存的 [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) 输出及 3 份 `samples/4.3.3_*` 样例日志；结果 4 来自 2025 年 3 月 11 日保存的 [`projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb)、[`projects/Florence-2/README.MD`](projects/Florence-2/README.MD) 与 [`projects/Florence-2/train-task.md`](projects/Florence-2/train-task.md)。

### 结果 1：第 4.1 节超参数估算公式与配置模板

第 4.1 节给出 3 条批大小与训练耗时估算公式，以及 3 份 Python 配置文件，覆盖优化器、混合精度、评估与保存步长和 LoRA 目标模块。

| 文件 | 覆盖范围 | 已核验的参数设置 |
|---|---|---|
| [`notes/4.1_training_time_and_batch_size_formulas.txt`](notes/4.1_training_time_and_batch_size_formulas.txt) | §4.1 估算公式 | 共 3 行，定义总训练时间、全局批大小与单卡批大小（`微批次大小 * 梯度累积步数`） |
| [`4.1.2_training_arguments_full_example.py`](4.1.2_training_arguments_full_example.py) | §4.1.2 完整 `TrainingArguments` | 共 18 项参数：`per_device_train_batch_size=4`、`per_device_eval_batch_size=4`、`gradient_accumulation_steps=2`（单卡批大小 8）、`optim="adamw_8bit"`、`learning_rate=1e-4`、`logging_steps=50`、`eval_steps=50`、`save_steps=100`、`num_train_epochs=3`、`warmup_ratio=0.1`、`lr_scheduler_type="linear"`、`gradient_checkpointing=True`，按硬件自动切换 `bf16`/`fp16` |
| [`4.1_training_arguments_snippets.py`](4.1_training_arguments_snippets.py) | §4.1.3–4.1.9 参数片段 | 共 5 段 `TrainingArguments`，展示 `per_device_train_batch_size=8`、`warmup_steps=500`、`optim="adamw_8bit"`、`bf16=True`、`eval_steps=500`、`save_steps=500`、`save_total_limit=3` |
| [`4.1.10_lora_config.py`](4.1.10_lora_config.py) | §4.1.10 `LoraConfig` | `r=16`、`lora_alpha=16`、`bias="none"`、`task_type="CAUSAL_LM"`，注入 7 个 `target_modules`（`k_proj`、`q_proj`、`v_proj`、`o_proj`、`gate_proj`、`down_proj`、`up_proj`） |

[`notes/4.1_training_time_and_batch_size_formulas.txt`](notes/4.1_training_time_and_batch_size_formulas.txt) 公式原文：

```text
总训练时间 = (epoch数 × 训练数据样本总量 ÷ 全局批大小) × 单步耗时
全局批大小 = 梯度累积步数 × 节点数量 × 每个节点的GPU个数 × 每个GPU的微批大小
批大小 = 微批次大小 × 梯度累积步数
```

局限：这 3 个脚本只构造配置对象，未包含训练循环与运行日志；在较新版 `transformers` 中需把 `evaluation_strategy="steps"` 改为 `eval_strategy="steps"`。

### 结果 2：第 4.2 节 Phi-3.5 样本格式化与 Phi 系列副本实测

第 4.2 节围绕 .NET / NEBULA SDK 代码生成微调 `microsoft/Phi-3.5-mini-instruct`，通过 4 轮样例演进收敛到 [`4.2.7_phi35_dataset_formatting.py`](4.2.7_phi35_dataset_formatting.py)：开启 `add_eos_token=True`、设置 `padding_side='left'` 与 `pad_token = unk_token`、注册 4 个特殊标记（`<|system|>`、`<|user|>`、`<|assistant|>`、`<|endoftext|>`）、过滤缺失的 `Question`/`Answer` 行，并在每条样本末尾拼接 `tokenizer.eos_token`（见 [`samples/4.2.7_special_tokens_map_eos_fragment.txt`](samples/4.2.7_special_tokens_map_eos_fragment.txt) 的 `<|endoftext|>`）。

| 演进阶段或副本实测 | 来源 | 已核验的配置或实测结果 |
|---|---|---|
| §4.2.2 首次微调失败样例 | [`samples/4.2.2_first_attempt_data_sample.txt`](samples/4.2.2_first_attempt_data_sample.txt) | 中文小样本导致输出混杂错误中文关键字（`使用 Qu.PaaS;`、`范围。上下文`） |
| §4.2.4 英文 CoT 样本 | [`samples/4.2.4_cot_english_data_sample.txt`](samples/4.2.4_cot_english_data_sample.txt) | 2 步英文链式推理分析配完整 ASP.NET MVC `HomeController`，调用 `User.Identity.GetCampEnglishName()` |
| §4.2.5 随机行交换增强 | [`samples/4.2.5_random_swapping_augmentation_sample.txt`](samples/4.2.5_random_swapping_augmentation_sample.txt) | 随机交换注释与变量声明的样例，可见 `{` 被错位到 `public ActionResult Index()` 上方 |
| §4.2.7 EOS 样本格式化 | [`4.2.7_phi35_dataset_formatting.py`](4.2.7_phi35_dataset_formatting.py) | `microsoft/Phi-3.5-mini-instruct` 配置 4 个特殊标记，`format_dataset(row)` 拼接为 `<|system|>...<|user|>\n{Question}\n<|assistant|>\n{Answer}<|endoftext|>\n` |
| `Phi-3.5-MoE-instruct` QLoRA（41.9B，16 专家，每 token 激活 2 专家） | [`projects/Phi-Model-Family/readme.md`](projects/Phi-Model-Family/readme.md)、[`wx-c70a2cccdf05.webp`](projects/Phi-Model-Family/images/wx-c70a2cccdf05.webp) | 4-bit NF4 QLoRA（`r=16`、`lora_alpha=16`，11 个目标模块含 `gate`、`w1`、`w2`、`w3`）可在单卡 `NVIDIA H100 NVL` 运行，显存占用 52,565 MiB / 95,830 MiB，GPU 利用率 71% |
| `Phi-4`（14B）AutoRound GPTQ 4-bit + vLLM | [`projects/Phi-Model-Family/readme.md`](projects/Phi-Model-Family/readme.md) | `bits=4`、`group_size=128`；vLLM（`gpu_memory_utilization=0.15` = 11.89 GiB / 79.25 GiB）加载权重 8.51 GiB + KV Cache 2.18 GiB；7 条提示耗时 4.4306 秒（1.58 req/s、总计 1,152 tokens、260.01 tokens/s） |

<img src="projects/Phi-Model-Family/images/wx-c70a2cccdf05.webp" width="900" alt="主机 h100vm 上的 nvidia-smi 截图：单卡 NVIDIA H100 NVL，驱动 535.183.01，CUDA 12.2，显存占用 52565 MiB / 95830 MiB，GPU 利用率 71%，功耗 261 W / 400 W；phi3.5-sft conda 环境的 python 进程占用 52016 MiB。">

[`projects/Phi-Model-Family/`](projects/Phi-Model-Family/) 中的作者实测截图：单卡 `NVIDIA H100 NVL` 上的 `nvidia-smi`，显存占用 52,565 MiB / 95,830 MiB，GPU 利用率 71%，其中 `phi3.5-sft` 环境的 `python` 进程占用 52,016 MiB。副本页面用它回答 `microsoft/Phi-3.5-MoE-instruct`（41.9B）做 4-bit QLoRA 需要什么 GPU：单卡 H100。

局限：私有训练数据 `/home/david/Phi3.5_20241031_1question.csv` 未放入仓库；[`projects/Phi-Model-Family/readme.md`](projects/Phi-Model-Family/readme.md) 还收录了 2 GPU `bf16` 全参数微调 `Phi-4`（`num_train_epochs=150`、`gradient_accumulation_steps=32`）以及 `Phi-3.5-Mini-instruct` 在 `iamtarun/python_code_instructions_18k_alpaca` 上训练 3 轮的 QLoRA 脚本（`checkpoint-393`），但未保存原始损失 CSV。

### 结果 3：第 4.3.3 节 Florence-2 LoRA 目标检测微调实测

2025 年 3 月 17 日，[`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) 在单卡 `NVIDIA A100 80GB PCIe`（驱动 560.35.05，CUDA 12.6）上对 `microsoft/Florence-2-base-ft`（`revision="refs/pr/6"`）执行 LoRA 微调，数据集为 Roboflow `marcelo-rovai-riila/box-versus-wheel-auto-dataset` 第 5 版（`florence2-od` 格式，类别为 `box` 与 `wheel`，`batch_size=2` 下每轮 68 个训练 batch、6 个验证 batch）。

| 指标（2025 年 3 月 17 日，`NVIDIA A100 80GB PCIe`） | 实测值 | 出处 |
|---|---|---|
| LoRA 配置 | `r=8`、`lora_alpha=8`、`lora_dropout=0.05`、`use_rslora=True`，注入 8 类目标模块（`q_proj`、`o_proj`、`k_proj`、`v_proj`、`linear`、`Conv2d`、`lm_head`、`fc2`） | `Florence2_LoRA_ObjectDetection.ipynb` 第 27 单元 |
| 可训练参数 / 总参数 | 1,929,928 / 272,733,896（0.7076%） | `Florence2_LoRA_ObjectDetection.ipynb` 第 27 单元 |
| 训练计划与速度 | `EPOCHS=30`、`LR=5e-6`，线性学习率调度，每轮训练约 18 秒、验证不足 1 秒 | `4.3.3_florence2_lora_train.py`、第 30 单元 |
| 平均训练损失（Epoch 1 → Epoch 30） | 6.3805 → 1.4797（Epoch 25 最低 1.4554） | `Florence2_LoRA_ObjectDetection.ipynb` 第 30 单元 |
| 平均验证损失（Epoch 1 → 最低 → Epoch 30） | 4.9283 → 1.8690（Epoch 16）→ 1.8783（Epoch 30） | `Florence2_LoRA_ObjectDetection.ipynb` 第 30 单元 |
| 验证集 mAP（`box`、`wheel`） | `map50_95`：0.88 · `map50`：0.95 · `map75`：0.93 | `Florence2_LoRA_ObjectDetection.ipynb` 第 35 单元 |
| 保存的适配器目录（`/content/florence2-lora/`） | 共 10 个文件（`total 12848`）；`adapter_model.safetensors` 为 7,747,264 字节（`7.39 MiB`）；`adapter_config.json` 为 817 字节 | [`samples/4.3.3_florence2_adapter_files.txt`](samples/4.3.3_florence2_adapter_files.txt)、第 38 单元 |

2025 年 3 月 17 日 Notebook 实测输出（第 27、30、35 单元）与 [`samples/4.3.3_florence2_adapter_files.txt`](samples/4.3.3_florence2_adapter_files.txt) 摘录：

```text
trainable params: 1,929,928 || all params: 272,733,896 || trainable%: 0.7076
Training Epoch 1/30:  68/68 [00:18]  Average Training Loss: 6.3805049237082985 | Validation Loss: 4.9282846848169966
Training Epoch 16/30: 68/68 [00:18]  Average Training Loss: 1.640938120729783  | Validation Loss: 1.8690208594004314
Training Epoch 30/30: 68/68 [00:18]  Average Training Loss: 1.4797345303437288 | Validation Loss: 1.8783089121182759
map50_95: 0.88 | map50: 0.95 | map75: 0.93
-rw-r--r-- 1 root root 7747264 Mar 17 14:41 adapter_model.safetensors
```

局限：Notebook 第 34 单元评估时调用的是被 PEFT 原地包装后的 `model.generate(...)` 以及已弃用的 `sv.Detections.from_lmm`；随书推理脚本 [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) 已改用 `peft_model.generate(...)` 与 `sv.Detections.from_vlm(vlm="florence_2", ...)`。验证损失在 Epoch 16 触底（1.8690，第 30 轮 1.8783），小数据集上存在轻微过拟合。

### 结果 4：Florence-2 副本全参数微调对照实测

[`projects/Florence-2/`](projects/Florence-2/) 副本还保存了 3 组冻结视觉塔的全参数微调日志，覆盖 `HuggingFaceM4/DocumentVQA` 与本地 `BlueJay` 目标检测数据集。

| 副本实验 | 基础模型与数据集 | 硬件与批大小配置 | 耗时 | 平均训练损失 | 平均验证损失 |
|---|---|---|---:|---:|---:|
| [`Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb)（2025 年 3 月 11 日） | `microsoft/Florence-2-large-ft` + `DocumentVQA` | 1 × `NVIDIA H100 NVL`，`batch_size=10`，1 epoch，`lr=1e-6`，3,947 训练步 / 535 验证步 | 训练 2:42:15 + 验证 11:39 | 0.8966 | 0.7106 |
| [`projects/Florence-2/README.MD`](projects/Florence-2/README.MD)（日期未记录） | `microsoft/Florence-2-base-ft` + `DocumentVQA` | GPU 虚拟机，`batch_size=20`，1 epoch，`lr=1e-6`，1,974 训练步 / 268 验证步 | 训练 2:49:29 + 验证 12:55 | 1.8126 | 0.7708 |
| [`projects/Florence-2/train-task.md`](projects/Florence-2/train-task.md)（日期未记录） | `microsoft/Florence-2-large` + `/root/BlueJayAnnotation`（`<BIRD_OD>`） | GPU 虚拟机，`batch_size=1`，7 epochs，`lr=1e-6`，每轮 144 训练步 / 35 验证步 | 每轮训练约 40 秒 + 验证约 6–7 秒 | 3.4285 → 2.1209 | 2.6094 → 2.3098 |

[`projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb) 训练日志原文（第 6 单元，2025 年 3 月 11 日）：

```text
Training Epoch 1/1: 100%|██████████| 3947/3947 [2:42:15<00:00,  2.47s/it]
Average Training Loss: 0.8966494457891071
Validation Epoch 1/1: 100%|██████████| 535/535 [11:39<00:00,  1.31s/it]
0.7105821662417082
Checkpoint saved at /root/models/florence2/checkpoint-epoch-1
Model saved at /root/models/florence2
```

局限：这 3 组实验的数据集与硬件均不相同，不能当作与 LoRA 同条件的对照实验。[`Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb) 第 3 单元将视觉塔参数设为 `param.is_trainable = False` 而非 PyTorch 标准的 `param.requires_grad = False`（[`train-task.md`](projects/Florence-2/train-task.md) 已修正），且第 6 单元在保存检查点后抛出 `NameError: name 'shutil' is not defined`。本地重新加载全参数检查点时还需把 `config.vision_config.model_type` 设为 `'davit'`。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| §4.2 在私有 NEBULA SDK CSV 上微调 `microsoft/Phi-3.5-mini-instruct` | 未记录 | 未记录 | 无价格：VM 规格未记录 |
| `Phi-Model-Family` 副本：在 `timdettmers/openassistant-guanaco` 上对 `microsoft/Phi-3.5-MoE-instruct` 做 4-bit QLoRA，1 个 Epoch | 1 块 `NVIDIA H100 NVL`，主机 `h100vm`，见副本页面在这段代码上方给出的 `nvidia-smi` 截图；VM 规格未记录 | 未记录 | 无价格：VM 规格未记录 |
| `Phi-Model-Family` 副本：`Phi-4` 的 AutoRound GPTQ 4-bit 量化（`nsamples=128`、`iters=256`） | 未记录：页面的资源截图指向本目录之外 | 未记录 | 无价格：VM 规格未记录 |
| `Phi-Model-Family` 副本：`Phi-4` 4-bit 模型的 vLLM 批量推理，7 条提示 | 一块显存 79.25 GiB 的 GPU（vLLM 日志）；GPU 型号和 VM 规格未记录 | 7 条提示共 4.4306 秒；引擎启动（显存分析、KV Cache、预热）17.27 秒 | 无价格：VM 规格未记录 |
| `Phi-Model-Family` 副本：`Phi-4` 的 `bf16` 全参数微调，`num_train_epochs=150` | 主机 `h1002gpuvm` 上的 2 块 GPU（`accelerate` 配置为 `num_processes: 2`）；GPU 型号和 VM 规格未记录 | 未记录 | 无价格：VM 规格未记录 |
| `Phi-Model-Family` 副本：在 `iamtarun/python_code_instructions_18k_alpaca` 上对 `Phi-3.5-Mini-instruct` 做 4-bit QLoRA，3 个 Epoch | 未记录：页面的 GPU 截图指向本目录之外 | 未记录 | 无价格：VM 规格未记录 |
| §4.3.3 数据准备：下载 Roboflow `box-versus-wheel-auto-dataset` 第 5 版（`florence2-od` 格式） | 1 块 `NVIDIA A100 80GB PCIe`，与 LoRA 训练在同一个 Notebook 中 | 未记录 | 无价格：VM 规格未记录 |
| §4.3.3 `microsoft/Florence-2-base-ft` 的 LoRA 训练，30 个 Epoch，2025 年 3 月 17 日 | 1 块 `NVIDIA A100 80GB PCIe`（驱动 560.35.05，CUDA 12.6）；VM 规格未记录 | 训练 8 分 50 秒（30 个 Epoch，每个 17 或 18 秒），另有 30 次验证，每次不到 1 秒；每个 Epoch 之后的样例渲染和检查点保存没有计时 | 无价格：VM 规格未记录 |
| §4.3.3 评测：在验证集上收集预测并计算 mAP（第 34、35 单元） | 1 块 `NVIDIA A100 80GB PCIe`，同一个 Notebook | 未记录 | 无价格：VM 规格未记录 |
| §4.3.3 用 [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) 做推理测试 | 未记录 | 未记录 | 无价格：VM 规格未记录 |
| `Florence-2` 副本：`microsoft/Florence-2-large-ft` 在 `DocumentVQA` 上全参数微调，1 个 Epoch，2025 年 3 月 11 日 | 1 块 `NVIDIA H100 NVL`（驱动 560.35.05，CUDA 12.6）；VM 规格未记录 | 训练 2 小时 42 分 15 秒 + 验证 11 分 39 秒 = 2 小时 53 分 54 秒 | 无价格：VM 规格未记录 |
| `Florence-2` 副本：`microsoft/Florence-2-base-ft` 在 `DocumentVQA` 上全参数微调，1 个 Epoch | 未记录：页面的 GPU 截图指向本目录之外 | 训练 2 小时 49 分 29 秒 + 验证 12 分 55 秒 = 3 小时 2 分 24 秒 | 无价格：VM 规格未记录 |
| `Florence-2` 副本：`microsoft/Florence-2-large` 在 `BlueJay` 上全参数微调，7 个 Epoch | 未记录 | 7 个 Epoch 共训练 4 分 39 秒 + 验证 44 秒 | 无价格：VM 规格未记录 |
| 离线测试（第 1 步） | 本机；实测环境为 Windows、Python 3.13.17 | 不到 1 秒：`Ran 13 tests in 0.090s`，墙钟时间 0.27 秒 | 无 Azure 费用 |

数据来源：LoRA 的耗时是 [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) 第 30 单元的 30 个训练进度条和 30 个验证进度条，GPU 型号见该 Notebook 第 2 单元的 `nvidia-smi` 输出。`Florence-2-large-ft` 的 GPU 和耗时见 [`projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb) 第 1、6 单元。`Florence-2-base-ft` 的耗时取自 [`projects/Florence-2/README.MD`](projects/Florence-2/README.MD) 中的训练日志，`BlueJay` 的耗时取自 [`projects/Florence-2/train-task.md`](projects/Florence-2/train-task.md) 中 7 个 Epoch 的日志；表中的合计是各进度条时间相加。`Phi-4` vLLM 的耗时和 79.25 GiB 的 GPU 取自 [`projects/Phi-Model-Family/readme.md`](projects/Phi-Model-Family/readme.md) 中的推理日志，同一页还有 `Phi-4` 全参数微调的 2 进程 `accelerate` 配置；`Phi-3.5-MoE-instruct` 那一行的 H100 NVL 取自截图 [`projects/Phi-Model-Family/images/wx-c70a2cccdf05.webp`](projects/Phi-Model-Family/images/wx-c70a2cccdf05.webp)。其他阶段在本目录没有留下日志、Notebook 输出或写明的耗时。离线测试的耗时是 2026 年 12 月 8 日运行第 1 步命令时测得的。所有行都没有价格：本目录写了 GPU 型号，但没有写 Azure VM 规格和区域，因此用不上 Azure Retail Prices API 的目录价（Linux 按需付费，2026 年 12 月 8 日读取）。表中不含模型和数据集下载、存储、网络和虚拟机空闲时间，本目录没有记录这些。

## 书中代码清单与项目副本

全部 15 个随书代码、公式与样例文件均保持印刷版原有文件名与路径：

| 章节 | 文件 | 说明 |
|---|---|---|
| 4.1 | [`notes/4.1_training_time_and_batch_size_formulas.txt`](notes/4.1_training_time_and_batch_size_formulas.txt) | 训练时间与全局批大小的估算公式 |
| 4.1.2 | [`4.1.2_training_arguments_full_example.py`](4.1.2_training_arguments_full_example.py) | 一个完整的 `TrainingArguments` 配置示例（18 项参数） |
| 4.1.3–4.1.9 | [`4.1_training_arguments_snippets.py`](4.1_training_arguments_snippets.py) | 批大小、学习率调度、优化器、BF16、评估/保存步骤的参数片段 |
| 4.1.10 | [`4.1.10_lora_config.py`](4.1.10_lora_config.py) | LoRA 的 `r` / `lora_alpha` 与 7 个 `target_modules` 设置 |
| 4.2.2 | [`samples/4.2.2_first_attempt_data_sample.txt`](samples/4.2.2_first_attempt_data_sample.txt) | 首次微调时的小规模数据样例（含模型错误输出） |
| 4.2.4 | [`samples/4.2.4_cot_english_data_sample.txt`](samples/4.2.4_cot_english_data_sample.txt) | 引入链式推理后的英文训练样例 |
| 4.2.5 | [`samples/4.2.5_random_swapping_augmentation_sample.txt`](samples/4.2.5_random_swapping_augmentation_sample.txt) | 随机交换代码行的数据增强样例 |
| 4.2.7 | [`samples/4.2.7_special_tokens_map_eos_fragment.txt`](samples/4.2.7_special_tokens_map_eos_fragment.txt) | Phi-3.5 `special_tokens_map.json` 中 `eos_token`（`<|endoftext|>`）定义片段 |
| 4.2.7 | [`4.2.7_phi35_dataset_formatting.py`](4.2.7_phi35_dataset_formatting.py) | Phi-3.5 分词器特殊标记、系统提示与训练样本格式化 |
| 4.3.3 | [`4.3.3_florence2_download_dataset.py`](4.3.3_florence2_download_dataset.py) | 下载 Roboflow 目标检测数据集（`florence2-od` 格式，第 5 版） |
| 4.3.3 | [`samples/4.3.3_florence2_annotations_sample.jsonl`](samples/4.3.3_florence2_annotations_sample.jsonl) | `annotations.jsonl` 单条标注格式样例 |
| 4.3.3 | [`4.3.3_florence2_lora_train.py`](4.3.3_florence2_lora_train.py) | Florence-2 LoRA 微调训练循环、启动与保存 |
| 4.3.3 | [`samples/4.3.3_florence2_adapter_files.txt`](samples/4.3.3_florence2_adapter_files.txt) | 训练产出的 `/content/florence2-lora/` 目录内容（10 个文件） |
| 4.3.3 | [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) | 加载基础模型 + LoRA adapter 做 `<OD>` 目标检测推理并可视化 |
| 4.3.3 | [`samples/4.3.3_florence2_inference_output.txt`](samples/4.3.3_florence2_inference_output.txt) | 保存的 `<OD>` 推理终端与 JSON 输出示例 |

第 4 章引用的 2 个完整 `david-share` 项目副本（保存在 `projects/` 下，快照日期 2026-09）：

| 目录 | 对应章节 | 内容 | 原始位置 |
|---|---|---|---|
| [`projects/Phi-Model-Family/`](projects/Phi-Model-Family/) | §4.2 | Phi-3.5 代码生成微调实践、Phi-3.5-MoE QLoRA 与 Phi-4 4-bit 量化/vLLM | [`Deep-Learning/Phi-Model-Family`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/Phi-Model-Family) |
| [`projects/Florence-2/`](projects/Florence-2/) | §4.3 | Florence-2 LoRA 目标检测与全参数微调 Notebook 及视觉任务文档 | [`Multimodal-Models/Florence-2`](https://github.com/david-xinyuwei/david-share/tree/master/Multimodal-Models/Florence-2) |

与印刷版的差异说明：

- §4.1.3–4.1.9 [`4.1_training_arguments_snippets.py`](4.1_training_arguments_snippets.py)：书中以 `...` 省略的其他参数改写为注释，使片段可被 Python 解析。
- §4.3.3 [`4.3.3_florence2_lora_train.py`](4.3.3_florence2_lora_train.py) 与 [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py)：补充了 [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) 中已存在但书中省略的 import 与 `DEVICE` 定义。

## 操作步骤

以下步骤先在本机运行 13 项离线测试，再说明如何运行章节 GPU 脚本与随书 Notebook 副本。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本章目录并运行 13 项离线单元测试 | `git clone`、`python -m unittest discover -s tests -v` | 数秒 |
| 2 | NVIDIA GPU 虚拟机 | 安装 9 个 Python 依赖包 | `pip install -r requirements.txt` | 未记录 |
| 3 | NVIDIA GPU 虚拟机 | 运行 §4.1 配置检查、§4.2.7 格式化或 §4.3.3 数据下载与推理 | `python 4.1.10_lora_config.py`、`python 4.3.3_florence2_lora_inference.py` | 未记录 |
| 4 | NVIDIA A100 / H100 虚拟机（可选） | 运行 `projects/` 中的 Florence-2 LoRA（30 轮）或全参数微调（1 轮）Notebook | 打开 [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) 或 [`projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb) | 约 10 分钟（LoRA，A100 80 GB）；约 2 小时 54 分钟（DocumentVQA 全参数，H100 NVL） |

第 1 步的离线测试耗时是 2026 年 12 月 8 日实测，第 4 步 DocumentVQA 的耗时是保存的 Notebook 进度条之和（见[耗时与费用](#耗时与费用)）；其余时间是首次运行的估计，不是实测。

前提条件：

- **离线检查（第 1 步）。** 只需 Python 3 标准库，不需要 GPU、网络、Hugging Face 令牌或 Roboflow API 密钥。
- **章节 GPU 脚本（第 2、3 步）。** 一台 NVIDIA GPU 虚拟机（书中实验使用 Azure A100 80 GB 与 H100 NVL，见[耗时与费用](#耗时与费用)），可访问 Hugging Face Hub 下载 `microsoft/Phi-3.5-mini-instruct` 与 `microsoft/Florence-2-base-ft`（`revision="refs/pr/6"`）；运行 [`4.3.3_florence2_download_dataset.py`](4.3.3_florence2_download_dataset.py) 需替换 `"YOUR_ROBOFLOW_API_KEY"`；运行 [`4.2.7_phi35_dataset_formatting.py`](4.2.7_phi35_dataset_formatting.py) 与 [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) 需替换为本地 CSV 与图片路径。
- **随书项目副本（第 4 步）。** Jupyter 与 [`projects/Florence-2/requirements.txt`](projects/Florence-2/requirements.txt)（Florence-2 另需 `flash_attn`、`timm`、`einops`；[`projects/Phi-Model-Family/`](projects/Phi-Model-Family/) 另需 `vllm`、`auto-round`、`bitsandbytes`、`trl`、`accelerate`）。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book-Edge-AI/Chapter4-Fine-Tuning
cd Code-of-Book-Edge-AI/Chapter4-Fine-Tuning
python -m unittest discover -s tests -v
```

最后一条命令不依赖 GPU 或网络，结束输出为：

```text
Ran 13 tests in <n>s

OK
```

### 2. 安装 GPU 依赖并运行章节脚本

```bash
pip install -r requirements.txt
python 4.1.10_lora_config.py
python 4.3.3_florence2_download_dataset.py
python 4.3.3_florence2_lora_inference.py
```

运行 [`4.3.3_florence2_download_dataset.py`](4.3.3_florence2_download_dataset.py) 前先填入你自己的 Roboflow API 密钥；运行 [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) 前将 `ADAPTER_PATH` 指向已训练好的 LoRA 目录，将 `IMAGE_PATH` 指向本地图片。运行成功时的输出格式如下（对应 [`samples/4.3.3_florence2_inference_output.txt`](samples/4.3.3_florence2_inference_output.txt)）：

```text
Loading base model...
Loading processor...
Loading LoRA adapter from: /content/florence2-lora
[推理] 读取图像: /var/3.png
[推理] 正在生成推理结果...
[推理] 解析检测框并可视化...
[完成] 已将检测结果保存至: result.jpg
```

### 3. 运行随书 Notebook 与项目副本

请端到端运行 [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb)，先构建 `train_loader`、`val_loader`、`peft_model`、`processor` 与 `render_inference_results`，再调用 `train_model(...)` 并保存 `/content/florence2-lora/`。如需运行 `Phi-3.5-MoE` QLoRA、`Phi-4` 4-bit AutoRound GPTQ + vLLM 或 `Phi-4` 2 GPU 全参数微调，请按 [`projects/Phi-Model-Family/readme.md`](projects/Phi-Model-Family/readme.md) 中的代码执行。

### 某一步停下来时

| 报错或现象 | 处理方法 |
|---|---|
| [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py) 输出 `Error: 图像路径不存在 -> /var/3.png` | 将 `IMAGE_PATH` 改为真实存在的本地图片路径，并将 `ADAPTER_PATH` 指向已保存的 LoRA 目录 |
| [`4.2.7_phi35_dataset_formatting.py`](4.2.7_phi35_dataset_formatting.py) 报 `/home/david/Phi3.5_20241031_1question.csv` `FileNotFoundError` | 将 `pd.read_csv(...)` 改为你本地包含 `Question` 与 `Answer` 列的 CSV 文件路径 |
| [`4.3.3_florence2_lora_train.py`](4.3.3_florence2_lora_train.py) 报 `NameError: name 'train_loader' is not defined`（或 `render_inference_results`） | 在 [`projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb`](projects/Florence-2/Florence2_LoRA_ObjectDetection.ipynb) 中依次运行前置单元构造数据加载器、`peft_model` 与可视化函数 |
| §4.1 脚本报 `TypeError: TrainingArguments.__init__() got an unexpected keyword argument 'evaluation_strategy'` | 在较新版 `transformers` 中将 `evaluation_strategy="steps"` 改为 `eval_strategy="steps"` |
| 在 `supervision>=0.31.0` 中遇到 `Detections.from_lmm is deprecated` 或 `AttributeError` | 参照 [`4.3.3_florence2_lora_inference.py`](4.3.3_florence2_lora_inference.py)，改用 `sv.Detections.from_vlm(vlm="florence_2", result=response, resolution_wh=image.size)` |
| 在 `transformers>=4.50` 加载 `microsoft/Florence-2-base-ft` 时出现 `GenerationMixin` 或 `AdamW is deprecated` 警告 | 从 `torch.optim` 导入 `AdamW`，并固定与 Florence-2 `revision="refs/pr/6"` 兼容的 `transformers` 版本 |
| 重新加载 Florence-2 全参数检查点时提示 `config.json` `FileNotFoundError` 或 `vision_config.model_type` 异常 | 核对检查点路径，并按 [`projects/Florence-2/train-task.md`](projects/Florence-2/train-task.md) 将 `config.vision_config.model_type` 设为 `'davit'` |
| [`projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb`](projects/Florence-2/Florence_2_Full_Fine_tunning.ipynb) 第 6 单元末尾报 `NameError: name 'shutil' is not defined` | 在清理代码前补充 `import shutil`；模型检查点在该报错前已保存完成 |
| [`4.3.3_florence2_download_dataset.py`](4.3.3_florence2_download_dataset.py) 报 Roboflow 鉴权失败 | 将 `"YOUR_ROBOFLOW_API_KEY"` 替换为 Roboflow 设置页获取的有效 API 密钥 |
