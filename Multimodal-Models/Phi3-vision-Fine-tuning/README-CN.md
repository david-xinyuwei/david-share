# Phi-3.5-Vision、Phi-4-multimodal 与 Qwen2-VL：Azure GPU 微调与边缘推理

[![Models](https://img.shields.io/badge/models-Phi--3.5--Vision%20%C2%B7%20Phi--4--multimodal%20%C2%B7%20Qwen2--VL-0078D4)](#目的)
[![Hardware](https://img.shields.io/badge/hardware-Azure%20NC40ads__H100__v5%20%C2%B7%20A100-0078D4)](#操作步骤)
[![Recorded](https://img.shields.io/badge/recorded-2024--06%20to%202026--01-0078D4)](#实现效果)
[![Book](https://img.shields.io/badge/book-Edge--Side%20AI%20%C2%A77.1-0078D4)](#目的)
[![Offline tests](https://img.shields.io/badge/offline%20tests-14%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.MD)

## 目的

把小型视觉语言模型和多模态模型适配到具体业务（电商商品质检、语音翻译、文档问答或护照 OCR），通常要同时解决两个问题：在有限显存内完成微调，以及在边缘端权衡推理速度、显存和准确率。本主题目录汇集了四项基于 Azure GPU 的实测工作，涵盖《Edge-Side AI: Training, Optimizing and Deploying Small Models》（2026）第 7 章 `§7.1.1` 与 `§7.1.2` 引用的配套项目（见 [Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models/](../../Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models/)）。三个原有独立目录——[SFT-Phi-4-mm/](SFT-Phi-4-mm/)、[Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/) 和 [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/)——于 2026 年 12 月 7 日并入本目录，原有文件保持不变，只有 Use-Unsloth-to-fine-tune-VLM 在 2026 年 12 月 9 日补了一个缺失的右括号，并注明一段代码不在页面中。全部工作围绕四个问题展开：

1. 在 Azure `NC40ads_H100_v5` 上用 Burberry 商品数据对 `microsoft/Phi-3.5-vision-instruct` 做全量微调后，模型能否在电商截图中提取品牌、商品描述和指定尺码价格，解决基座模型答错的问题？完整指南见 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)。
2. 在单卡 H100 NVL 上分别对 `microsoft/Phi-4-multimodal-instruct` 的音频编码器（CoVoST-2 上训练 `speech` LoRA）和视觉编码器（PMC-VQA 上训练 `vision` LoRA 与 `image_embed`）做监督微调，训练耗时、显存和指标如何？见 [SFT-Phi-4-mm/](SFT-Phi-4-mm/)。
3. 使用 Unsloth 4-bit LoRA 并限制图像分辨率后，在 `HuggingFaceM4/DocumentVQA` 上微调 `unsloth/Qwen2-VL-7B-Instruct` 200 步如何控制长图像 token 序列带来的显存开销？见 [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/)。
4. 在边缘端用 Hugging Face Transformers（FP16 与 BitsAndBytes INT4）、vLLM 和 ONNX Runtime 运行 `Phi-3-vision-128k-instruct` 的延迟与显存如何取舍，且在 13 字段美国护照 OCR 对比中哪款 VLM 准确率最高？见 [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/)。

答案见[实现效果](#实现效果)。如需检出本目录、运行 [docs/TESTING_CN.md](docs/TESTING_CN.md) 记录的 14 项离线测试，或在 Azure GPU VM 上复现任一章节流程，请按[操作步骤](#操作步骤)执行。原 Phi-3.5-Vision 全套数据准备、训练和推理代码保留在 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)。

<img src="images/4.png" width="900" alt="2024 年 6 月 1 日 09:15:01 在 Jupyter cell 中运行 nvidia-smi 的输出：1 块 NVIDIA H100 NVL 处于空闲，显存占用 7 MiB / 95,830 MiB，GPU 利用率 0%，功耗 60 W / 400 W，温度 29 C，没有运行中的进程，驱动 535.54.03，CUDA 12.2。">

图示内容：[docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) 做 Phi-3.5-Vision 微调所用的 Azure `NC40ads_H100_v5` VM 上的 `nvidia-smi` 输出，拍摄于 2024 年 6 月 1 日，当时 GPU 空闲：单卡 NVIDIA H100 NVL 只占用 7 MiB / 95,830 MiB 显存，没有运行中的进程（驱动 535.54.03，CUDA 12.2）。作者实测截图，来自 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)。

开始之前要知道 4 点：

- **实验时间与当时的状态：**四项实测跨度为 2024 年 6 月至 2026 年 1 月（`Phi-3-Vision` 边缘推理为 2024 年 6 月 24 日至 28 日；`Phi-3.5-Vision` 微调的截图日期为 2024 年 6 月 1 日和 2025 年 1 月 12 日；Unsloth `Qwen2-VL-7B` 微调为 2024 年 12 月 5 日；`Phi-4-multimodal` 微调为 2025 年 3 月 31 日；多 VLM 护照 OCR 对比更新于 2026 年 1 月）。关于 vLLM `v0.5.0.post1` 对 Phi-3-V 处于预览阶段、vLLM FP8 仍在开发、`nvidia-ammo` 弃用并更名为 `nvidia-modelopt` 以及 ONNX Runtime 依赖 CUDA 11 的说明，均反映 2024 年 6 月当时的状态。
- **书稿引用路径与子目录保持原样：**根目录 `README.MD`（保留大写 `.MD`）、`README-CN.md` 及三个并入子章节保持原文件名，内容除上面说明的更正外保持原样，确保《Edge-Side AI》（`§7.1.1`、`§7.1.2`）中的引用路径持续可用。
- **离线测试与 GPU 运行边界：**`tests/test_offline.py` 中的 14 项 `unittest` 仅依赖 Python 3.10+ 标准库。执行模型训练或推理需要 Azure GPU VM（如 [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) 或 A100 80 GB 虚拟机）以及 Hugging Face 模型与数据下载。
- **已记录的缺失项：**Phi-4-multimodal 章节日志未贴出微调前 BLEU 以及 PMC-VQA 训练前后的准确率数值；Phi-3.5-Vision 与 Unsloth 章节的训练代码嵌在 Markdown 正文中，未单独拆为 `.py` 文件。

## 实现效果

按工作的先后顺序，4 个结果：

1. [在 Azure NC40ads_H100_v5 上用 Burberry 数据微调 Phi-3.5-Vision 学会了商品信息提取](#结果-1在-azure-nc40ads_h100_v5-上用-burberry-数据微调-phi-35-vision-学会了商品信息提取)：在单卡 94GB NVIDIA H100 NVL 上全量微调 `microsoft/Phi-3.5-vision-instruct`（训练集占比 0.9，最大长度 512，梯度累积 64，每 150 步评估一次）后，对跨品牌 Nike 电商页面推理能准确返回尺码 `6.5` 的价格 `$115.00` 及型号 `DD1503-101`，而微调前两代基座模型均答错。
2. [Phi-4-multimodal 在单卡 H100 上分别完成了音频与视觉编码器 SFT](#结果-2phi-4-multimodal-在单卡-h100-上分别完成了音频与视觉编码器-sft)：音频 SFT 在 50000 条 CoVoST-2 训练样本（200 条评估样本）上运行 1170 步，耗时 4835.1682 s（31.023 samples/s），训练损失 0.44810804087891537，有日志的这次 `en_zh-CN` 训练微调后 BLEU 为 5.03（另一次 `en_sl` 训练让模型获得英语语音译斯洛文尼亚语能力）；视觉 SFT 在 8000 条 PMC-VQA 样本（500 条评估样本，最大长度 8192）上于 epoch 1.56 至 1.7 间记录步损失 0.0669 至 0.144。
3. [Unsloth 4-bit LoRA 在受限显存下完成 Qwen2-VL-7B-Instruct 的 DocumentVQA 微调](#结果-3unsloth-4-bit-lora-在受限显存下完成-qwen2-vl-7b-instruct-的-documentvqa-微调)：将输入图像最长边限制在 768 像素（避免 2667x1786 大图生成约 2000 个图像 token，相比之下 200x300 图像约 235 个 token）并启用 4-bit LoRA（`r = 16`，`max_seq_length = 1024`），在 1000 条 DocumentVQA 样本上训练 200 步生成 `outputs/checkpoint-200/`，并在加载的 10 条验证文档中的第一条上做了推理验证。
4. [边缘推理在延迟与显存间权衡，Qwen2-VL-7B FP16 在 13 字段护照 OCR 达到 100%](#结果-4边缘推理在延迟与显存间权衡qwen2-vl-7b-fp16-在-13-字段护照-ocr-达到-100)：2024 年 6 月 Phi-3-Vision 美国护照 OCR 测试中，H100 上 vLLM FP16 耗时 2.96 s（约 22 GB 显存），快于 Hugging Face FP16（8.5 s）和精度偏低的 ONNX（约 4 s，约 11 GB），A100 上 INT4 将显存从约 12 GB 降到 6 GB（17 s 对比 13 s）；2026 年 1 月 A100 80GB 五模型对比中，仅 `Qwen2-VL-7B` FP16 达到 13/13（100%，32.94 s，15.49 GB），而 `Qwen2-VL-7B-AWQ`（1.27 s，6.49 GB）、`Qwen2-VL-2B`（6.36 s）、`Phi-4-multimodal`（11.34 s）与 `Phi-3-Vision`（约 8 s）均为 11/13（85%）。

数据来源：结果 1 来自在 Azure `NC40ads_H100_v5` 上的实测记录，归档于 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) 及 `images/` 截图，截图日期为 2024 年 6 月 1 日和 2025 年 1 月 12 日。结果 2 来自在 `NC40ads_H100_v5` 上的训练日志与截图，见 [SFT-Phi-4-mm/](SFT-Phi-4-mm/)，其中 `nvidia-smi` 截图的日期是 2025 年 3 月 31 日。结果 3 来自 2024 年 12 月 5 日的 Unsloth 实测，见 [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/)。结果 4 来自 2024 年 6 月 24 日至 28 日的 Notebook（[Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb](Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb)）、[Phi3-vision-Inference-on-Edge/1phi3v.py](Phi3-vision-Inference-on-Edge/1phi3v.py) 以及 2026 年 1 月 A100 80 GB 护照 OCR 对比脚本，见 [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/)。离线一致性检查见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 结果 1：在 Azure NC40ads_H100_v5 上用 Burberry 数据微调 Phi-3.5-Vision 学会了商品信息提取

在 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) 归档的实测中（截图日期为 2024 年 6 月 1 日和 2025 年 1 月 12 日），微调前 `Phi-3-v` 与 `Phi-3.5-v` 基座模型面对问题 `"1.what is the price in 6.5? 2.What is the good?"` 均给出错误答案（`images/7.png`、`images/8.png`）。使用 `DBQ/Burberry.Product.prices.United.States` 在一台 Azure `NC40ads_H100_v5`（NVIDIA H100 NVL 94GB）上对 `microsoft/Phi-3.5-vision-instruct` 全量微调 1 个 epoch：

| 项目 | 参数配置或实测数值 | 来源 |
|---|---|---|
| 数据划分与超参 | 训练集占比 `0.9` / 验证集 `0.1`，`max_length = 512`，`batch_size = 1`，`accumulation_steps = 64`，`lr = 5e-5`，`eval_interval = 150` | [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) |
| 训练汇总（1 epoch） | `2,732` 步，2024 年 6 月 1 日 09:15 GPU 空闲时显存为 `7 MiB / 95,830 MiB`，验证损失 `0.11846`，平均训练损失 `0.63825`，末步批次损失 `0.1208`；这份 W&B 汇总属于项目 `davidwei-phi3-v` 的 run `celestial-sea-5`（日志目录日期为 2024 年 6 月 1 日），而训练代码记录到项目 `davidwei-phi35-v`，该项目的模型 artifact `davidwei-phi35-v:v1`（8.3 GB）创建于 2025 年 1 月 12 日 | `images/4.png`、`images/6.png`、`images/9.png`、`images/12.png`、`images/10.png` |
| 保存产物 | `/root/phi35v-saved_models/best_model`，并从 `microsoft/Phi-3-vision-128k-instruct` 补齐 3 个处理器文件 | [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) |

<img src="images/6.png" width="900" alt="项目 davidwei-phi3-v 中 run celestial-sea-5 结束时打印的 Weights and Biases 运行历史与汇总：Step 2732，Epoch 0，Batch Loss 0.1208，Average Training Loss 0.63825，Average Training Price Error 2377.34226，Validation Loss 0.11846，Validation Price Error Average 403.80263；日志在 ./wandb/run-20240601_103239-c1x5amoy/logs。">

图示内容：Weights & Biases 在第 2,732 步（Epoch 0）的运行汇总，记录验证损失 `0.11846` 与平均训练损失 `0.63825`；这个 run 是 `celestial-sea-5`，记录到项目 `davidwei-phi3-v`，日志目录日期为 2024 年 6 月 1 日。作者实测截图，来自 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)。

<img src="images/9.png" width="900" alt="用户 davidsajare 的 Weights and Biases 首页，列出项目 davidwei-phi35-v（已加星标）、davidwei-phi35-v-test、davidwei-phi3-v-test、davidwei-phi3-v 和 model-registry，顶部提示已超出 100 GB 免费存储。">

图示内容：Weights & Biases 首页上作者的项目列表，其中有 `davidwei-phi35-v` 和 `davidwei-phi3-v`；图中没有损失曲线。作者实测截图，来自 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)。

将微调后的模型用于跨品牌 Nike 电商页面截图（`images/7.jpg`，提示词 `1.what is the price in 6.5? 2.What is the good?`），推理输出如下：

```text
Predicted Text: 1. The price for size 6.5 is $115.00. 2. The good is Nike Dunk Low DD1503-101 Women's White Black Leather Sneaker Shoes Size 9 PRO43.
```

范围与边界：只输入不含电商页面信息的单张鞋图时，模型只能识别品牌和外观特征，无法识别价格；`Validation Price Error (Average)` 在最终的 W&B 运行汇总（`images/6.png`）中仍为 `403.80263`，因为脚本里的 `extract_price_from_predictions` 仅截取预测文本最后一个空白分词转浮点。

### 结果 2：Phi-4-multimodal 在单卡 H100 上分别完成了音频与视觉编码器 SFT

2025 年 3 月 31 日（SFT 期间 `nvidia-smi` 截图的日期），[SFT-Phi-4-mm/](SFT-Phi-4-mm/) 在 Azure `NC40ads_H100_v5`（NVIDIA H100 NVL 94GB，`torch==2.6.0`、`transformers==4.48.2`、`flash_attn==2.7.4.post1`、`peft==0.13.2`）上用两套脚本分别微调 `microsoft/Phi-4-multimodal-instruct`：

| 模态任务 | 数据集与规模 | 适配器与训练设置 | 已记录训练指标 | 微调后结果 |
|---|---|---|---|---|
| 音频编码器（`3.py`） | `facebook/covost2`（源语料 Mozilla Common Voice Corpus 4，`en_zh-CN`、`en_id`、`en_sl`），`50000` 训练 / `200` 评估 | `speech` LoRA，`batch_size = 128`，`batch_size_per_gpu = 32`，`3` epochs，`lr = 4.0e-5` | `1170` 步耗时 `4835.1682` s（`1:20:35`），`31.023` samples/s，`0.242` steps/s，`train_loss = 0.44810804087891537` | 有日志的这次训练从 `english2chinese`（`en_zh-CN`）重新加载模型后得到 `BLEU = 5.03`（`5.033743737529671`，`hyp_len = 218`，`ref_len = 239`）；`en_sl` 训练新增英语语音译斯洛文尼亚语能力，配套三标签页 Gradio 界面 |
| 视觉编码器（`10.py`） | `xmcmic/PMC-VQA`，`8000` 训练 / `500` 评估，`max_length = 8192`，`dynamic_hd = 36` | `vision` LoRA + 解冻 `image_embed`（删除 `audio_embed` 与 `speech` LoRA），`batch_size = 16`，`batch_size_per_gpu = 1`，`3` epochs | epoch `1.56` 至 `1.7` 步损失 `0.0669` 至 `0.144` | 通过 Gradio 图像多选标签页验证（`SFT-Phi-4-mm/images/4.png`） |

[SFT-Phi-4-mm/](SFT-Phi-4-mm/) 记录的音频 SFT 日志片段：

```text
{'train_runtime': 4835.1682, 'train_samples_per_second': 31.023, 'train_steps_per_second': 0.242, 'train_loss': 0.44810804087891537, 'epoch': 2.99}
100%|...| 1170/1170 [1:20:35<00:00,  4.13s/it]
BLEU = 5.03 7.3/5.6/5.6/4.2 (BP = 0.908 ratio = 0.912 hyp_len = 218 ref_len = 239)
BLEU Score after finetuning: 5.033743737529671
```

<img src="SFT-Phi-4-mm/images/3.png" width="900" alt="2025 年 3 月 31 日 09:18:36 在主机 h100vm 的 ~/phi4-mm/output 目录下、Phi-4-multimodal 微调期间的 nvidia-smi 截图：NVIDIA H100 NVL 显存占用 59,990 MiB / 95,830 MiB（python 进程 59,882 MiB），GPU 利用率 77%，功耗 337 W / 400 W，温度 75 C，驱动 560.35.05，CUDA 12.6。">

图示内容：2025 年 3 月 31 日 Phi-4-multimodal SFT 期间 H100 NVL 的资源占用（`59,990 MiB / 95,830 MiB` 显存，77% GPU 利用率，337 W）。作者实测截图，来自 [SFT-Phi-4-mm/](SFT-Phi-4-mm/)。

范围与边界：章节日志摘录未保留微调前 BLEU 以及 PMC-VQA 训练前后的准确率数字；两套脚本以代码块形式记录在 `SFT-Phi-4-mm/readme.md` 中，未单独提交为 `.py` 文件。

### 结果 3：Unsloth 4-bit LoRA 在受限显存下完成 Qwen2-VL-7B-Instruct 的 DocumentVQA 微调

2024 年 12 月 5 日，[Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/) 使用 Unsloth（Unsloth 与 PyTorch 的版本未记录）在 `HuggingFaceM4/DocumentVQA`（`train[:1000]`）上微调 `unsloth/Qwen2-VL-7B-Instruct`，应对 VLM 长图像 token 序列带来的显存压力：

| 因素或结果 | 已记录数值 | 来源 |
|---|---|---|
| 视觉编码器参数与图像 token | 视觉编码器仅增加约 `670` million 参数（`7.62` B 增至 `8.29` B），显存瓶颈来自图像 token 序列长度：`200x300` 像素约 `235` 个 token，而 `2667x1786` 像素接近 `2000` 个 token；12 GB 显存 GPU 建议把最长边限制在 `768` 像素 | [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/) |
| Unsloth 4-bit LoRA 配置 | `load_in_4bit = True`，`use_gradient_checkpointing = "unsloth"`，对视觉、语言、注意力与 MLP 模块施加 LoRA（`r = 16`，`lora_alpha = 16`），`per_device_train_batch_size = 8`，`gradient_accumulation_steps = 16`，`max_steps = 200`，`max_seq_length = 1024`，`optim = "paged_adamw_8bit"` | [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/) |
| 200 步训练与显存实测 | `200` 步（约 `25.6` 个 epoch：`200 × 8 × 16` = `25,600` 个样本 ÷ `1,000` 条数据，见 [Use-Unsloth-to-fine-tune-VLM/readme.md](Use-Unsloth-to-fine-tune-VLM/readme.md)；可训练参数量和耗时未记录），训练损失从第 25 步 `2.369200` 降至第 200 步 `0.696900`，GPU 显存 `76,759 MiB / 95,830 MiB`（利用率 `100%`）；推理时将 `outputs/checkpoint-200/` 挂载到 `Qwen/Qwen2-VL-7B-Instruct` 并在 `validation[:10]` 上验证 | `Use-Unsloth-to-fine-tune-VLM/images/4.png`、`Use-Unsloth-to-fine-tune-VLM/images/5.png` |

<img src="Use-Unsloth-to-fine-tune-VLM/images/4.png" width="900" alt="2024 年 12 月 5 日 06:15:52 在主机 h100vm 上、Unsloth 训练期间的 nvidia-smi 终端截图：NVIDIA H100 NVL 显存占用 76,759 MiB / 95,830 MiB（qianwenvl 环境的 python 进程 76,630 MiB），GPU 利用率 100%，功耗 394 W / 400 W，温度 68 C，驱动 560.35.03，CUDA 12.6。">

图示内容：2024 年 12 月 5 日 Unsloth 训练期间的 `nvidia-smi`，训练进程占用 `95,830 MiB` 中的 `76,759 MiB`，GPU 利用率 100%。作者实测截图，来自 [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/)。

<img src="Use-Unsloth-to-fine-tune-VLM/images/5.png" width="900" alt="每 25 步记录一次的训练损失表：第 25 步 2.369200，第 50 步 1.032500，第 75 步 0.961100，第 100 步 0.892700，第 125 步 0.870000，第 150 步 0.785000，第 175 步 0.743600，第 200 步 0.696900。">

图示内容：200 步 Unsloth 训练每 25 步记录一次的训练损失，从第 25 步的 `2.369200` 降到第 200 步的 `0.696900`。作者实测截图，来自 [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/)。

范围与边界：Unsloth 免费版仅支持单 GPU 训练；章节正文仅展示了 `validation[:10]` 第 0 条文档（`"What is name of university?"`）的推理结果，未列出全部 10 条验证样本的汇总准确率。

### 结果 4：边缘推理在延迟与显存间权衡，Qwen2-VL-7B FP16 在 13 字段护照 OCR 达到 100%

[Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/) 记录了两阶段实测：2024 年 6 月 `microsoft/Phi-3-vision-128k-instruct` 的多推理后端对比（美国护照 `usa-passport.jpg`、中国身份证 `1.png` 以及耗时 `4.555504083633423` s 的交通图 `car.jpg`），以及 2026 年 1 月在 NVIDIA A100 80 GB 上针对美国护照 13 个字段的五模型对比（每模型以 `do_sample=False` / `temperature=0` 确定性运行 3 次，真值 Surname 为 `GUPTA`、Given Names 为 `RAHUL RAM`）。

2024 年 6 月 `Phi-3-vision-128k-instruct` 推理框架对比（美国护照 OCR）：

| 推理后端与精度 | 硬件 | 耗时 | GPU 显存 | 实测质量 |
|---|---|---:|---:|---|
| Hugging Face Transformers，BitsAndBytes INT4 | Azure NC A100 | 约 17 s | 6 GB | 英文 OCR 精度不降，但推理变慢 |
| Hugging Face Transformers，FP16 | Azure NC A100 | 约 13 s | 约 12 GB | 英文 OCR 准确；中文身份证姓名与住址识别不准 |
| Hugging Face Transformers，FP16 | NVIDIA H100 NVL | 8.5 s | 约 vLLM 的 1/3 | 识别准确；不预分配大块 KV cache |
| vLLM `v0.5.0.post1`，FP16（源码编译） | NVIDIA H100 NVL | 2.96 s | 约 22 GB（权重 `7.7732 GB`） | H100 上速度最快；预分配 KV cache 推高显存 |
| ONNX Runtime GenAI（`1phi3v.py -m cuda-fp16`） | NVIDIA H100 NVL | 约 4 s | 约 11 GB | 扫描字段不全，准确率低于 HF 和 vLLM |

2026 年 1 月 NVIDIA A100 80 GB 五模型美国护照 OCR 对比（13 个字段，每模型确定性运行 3 次）：

| 模型 | 参数量 | 量化 | 显存 | 耗时 | 准确率 | Surname 输出 |
|---|---|---|---:|---:|---:|---|
| `Qwen2-VL-7B` FP16 | 7B | 无 | 15.49 GB | 32.94 s | 13/13（100%） | `GUPTA`（唯一 100%） |
| `Qwen2-VL-7B-AWQ`（vLLM） | 7B | 4-bit | 6.49 GB（少 58%） | 1.27 s（快 26x） | 11/13（85%） | `USAGUPTA`（混入 MRZ 国家码） |
| `Qwen2-VL-2B` | 2B | 无 | 约 5 GB | 6.36 s | 11/13（85%） | `RAM`（姓名混淆） |
| `Phi-4-multimodal` | 5.6B | 无 | 约 12 GB | 11.34 s | 11/13（85%） | `USAGUPTA`（MRZ 解析错误） |
| `Phi-3-Vision` | 4.2B | 无 | 约 8 GB | 约 8 s | 11/13（85%） | `GUPTA`（格式问题） |

范围与边界：2026 年 1 月基准测试基于单张美国护照样本（`images/usa-passport.jpg`）；每个模型 3 次运行输出完全一致，说明 `P<USAGUPTA...` 国家码拼接属于系统性错误，而非采样波动。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步） | 本机，只用 CPU | 不到 1 秒：2026 年 12 月 8 日运行，14 项测试用时 0.195 s | 不产生 Azure 费用 |
| Phi-3.5-Vision：Burberry 数据准备（第 2 步） | Azure `NC40ads_H100_v5`，1 × NVIDIA H100 NVL 94 GB | 未记录 | 每小时 6.98 美元（East US） |
| Phi-3.5-Vision：全量微调 1 个 epoch（第 2 步） | 同一台 VM | 未记录 | 每小时 6.98 美元（East US） |
| Phi-3.5-Vision：在 Nike 商品页上做推理验证（第 2 步） | 同一台 VM | 未记录 | 每小时 6.98 美元（East US） |
| Phi-4-multimodal 音频 SFT，有日志的 `en_zh-CN` 训练，3 个 epoch 共 1,170 步（第 3 步） | Azure `NC40ads_H100_v5`，1 × NVIDIA H100 NVL 94 GB | 1 小时 20 分 35 秒（`train_runtime` 4835.1682 s） | 9.37 美元（East US） |
| Phi-4-multimodal 音频：SFT 后的 BLEU 评估，7 个批次（第 3 步） | 同一台 VM | 22 秒 | 0.04 美元（East US） |
| Phi-4-multimodal 视觉 SFT，3 个 epoch（第 3 步） | 同一台 VM | 未记录 | 每小时 6.98 美元（East US） |
| Unsloth `Qwen2-VL-7B` 4-bit LoRA 训练 200 步及其推理验证（第 4 步） | 1 × NVIDIA H100 NVL（95,830 MiB），主机名 `h100vm` | 未记录 | 未记录 VM 规格，因此没有目录价 |
| `Phi-3-vision-128k-instruct` 用 Hugging Face INT4 和 FP16 各推理一张护照图片（2024 年 6 月） | Azure NC A100 VM，1 × NVIDIA A100 80GB PCIe | 每张图片约 17 秒（INT4）和约 13 秒（FP16） | 未记录 VM 规格，因此没有目录价 |
| `Phi-3-vision-128k-instruct` 用 Hugging Face FP16、vLLM 和 ONNX Runtime GenAI 各推理一张护照图片（2024 年 6 月） | Azure `NC40ads_H100_v5`，1 × NVIDIA H100 NVL 94 GB | 每张图片 8.5 秒、2.96 秒和约 4 秒 | 每张图片 0.01 到 0.02 美元（East US） |
| 五模型护照 OCR 对比，每个模型跑 3 次（2026 年 1 月，第 5 步） | NVIDIA A100 80 GB | 每次 1.27 秒到 32.94 秒 | 未记录 VM 规格，因此没有目录价 |

数据来源：离线测试的耗时是 2026 年 12 月 8 日用 `python -m unittest discover -s tests` 实测的。Phi-4-multimodal 音频的耗时取自 [SFT-Phi-4-mm/](SFT-Phi-4-mm/) 训练日志里的 `train_runtime` 一行和 `running eval` 进度条；这份日志从 `english2chinese` 重新加载模型，这是 `en_zh-CN` 命令的输出目录。单张图片的推理耗时取自 [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/) 的正文和 [Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb](Phi3-vision-Inference-on-Edge/Phi3-vision-Inference-on-Edge.ipynb) 保存的输出。VM 规格 `NC40ads_H100_v5` 取自 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)、[SFT-Phi-4-mm/](SFT-Phi-4-mm/) 和 [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/) 里的 Azure 表格；Unsloth 章节没有写 VM，它的 GPU 和主机名取自 [Use-Unsloth-to-fine-tune-VLM/images/4.png](Use-Unsloth-to-fine-tune-VLM/images/4.png)。本目录没有日志或截图记录 Burberry 微调和 Unsloth 训练的时长，所以这里不采用操作步骤表里的约 25 分钟和 1 小时 11 分 02 秒。价格是 Azure Retail Prices API 的目录价（Linux 按需付费，2026 年 12 月 8 日读取）：`Standard_NC40ads_H100_v5` 在 East US 每小时 6.98 美元；项目没有写区域，所以按 East US 计算。这些数字不含模型和数据集下载、模型加载、VM 空闲时间、存储、网络和 Weights & Biases，也不含基座模型对比用到的 chat playground 部署（`images/7.png`、`images/8.png`），这些部署的类型和价格没有记录；整个项目没有用到 Azure OpenAI token。

## 操作步骤

先检出本目录运行 14 项离线测试，再按需进入对应章节在 GPU 虚拟机上复现训练或推理流程。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 稀疏检出本目录并运行 14 项离线测试 | `git sparse-checkout set Multimodal-Models/Phi3-vision-Fine-tuning` 后运行 `python -m unittest discover -s tests -v` | 数秒 |
| 2 | Azure H100 VM（可选） | 运行 Phi-3.5-Vision Burberry 微调并补齐处理器文件 | 按 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) 执行数据准备、训练与 `wget` 命令 | 约 25 分钟（1 epoch） |
| 3 | Azure H100 VM（可选） | 运行 Phi-4-multimodal 音频或视觉编码器 SFT | `python 3.py --common_voice_dir ./ --lang en_sl` 或 `python 10.py --num_train_epochs 3 --output_dir "./sft-vqa"` | 1 小时 20 分 35 秒（音频，有日志的 `en_zh-CN` 训练）；未记录（视觉） |
| 4 | 单卡 Linux GPU VM（可选） | 运行 Unsloth 4-bit LoRA VLM 微调 | 运行 [Use-Unsloth-to-fine-tune-VLM/](Use-Unsloth-to-fine-tune-VLM/) 中的训练代码单元 | 1 小时 11 分 02 秒（H100 上 200 步） |
| 5 | Azure A100 或 H100 VM（可选） | 运行护照 OCR 多模型对比脚本或 ONNX 边缘推理 | `python scripts/test_qwen2vl_7b.py images/usa-passport.jpg` 或 `python3 1phi3v.py -m cuda-fp16` | 单次 1.27 s 至 32.94 s |

第 3 步（音频）和第 5 步的耗时来自有日志的运行；第 2 步和第 4 步的耗时是首次运行的估计，不是实测。

前置条件：

- **离线测试（步骤 1）。**仅需 Git 与 Python 3.10+ 标准库，不需要 GPU、Azure 账号、网络访问或模型下载。
- **GPU 硬件（步骤 2–5）。**步骤 2 与步骤 3 在 Azure [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series)（NVIDIA H100 NVL 94 GB）上完成；步骤 4 有记录的训练在单卡 H100 NVL 上占用 76,759 MiB / 95,830 MiB 显存（Unsloth 免费版仅支持单卡）；步骤 5 脚本分别面向 8 GB+（`Qwen2-VL-2B`）、16 GB+（`Phi-4-multimodal`）或 A100 80 GB / H100 GPU。
- **Python 依赖与外部数据。**步骤 2 需要 `torch`、`transformers`、`datasets`、`torchvision`、`pandas`、`Pillow`、`wandb`（项目 `davidwei-phi35-v`）。步骤 3 固定 `flash_attn==2.7.4.post1`、`torch==2.6.0`、`transformers==4.48.2`、`accelerate==1.3.0`、`soundfile==0.13.1`、`pillow==11.1.0`、`scipy==1.15.2`、`torchvision==0.21.0`、`backoff==2.2.1`、`peft==0.13.2`，且 CoVoST-2 需要本地解压 Mozilla Common Voice Corpus 4 音频。步骤 4 需要 `unsloth`、`trl`、`datasets`、`peft`。步骤 5 依赖见 `Phi3-vision-Inference-on-Edge/requirements.txt`（`transformers`、`torch`、`accelerate`、`qwen-vl-utils`、`pillow`、`vllm`、`onnxruntime_genai`）。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/Phi3-vision-Fine-tuning
cd Multimodal-Models/Phi3-vision-Fine-tuning

python -m unittest discover -s tests -v
```

最后一条命令不需要 GPU 或网络访问，结束时输出：

```text
Ran 14 tests in <n>s

OK
```

### 2. 运行各章节训练或推理流程

在 GPU 虚拟机上执行 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) 或各子章节记录的命令：

```bash
# 保存 /root/phi35v-saved_models/best_model 后补齐 Phi-3.5-Vision 处理器文件
cd /root/phi35v-saved_models/best_model
wget https://huggingface.co/microsoft/Phi-3-vision-128k-instruct/resolve/main/preprocessor_config.json
wget https://huggingface.co/microsoft/Phi-3-vision-128k-instruct/resolve/main/processing_phi3_v.py
wget https://huggingface.co/microsoft/Phi-3-vision-128k-instruct/resolve/main/image_processing_phi3_v.py

# Phi-4-multimodal 音频与视觉 SFT（将 SFT-Phi-4-mm/ 中代码保存为 3.py / 10.py 后执行）
python 3.py --common_voice_dir ./ --lang en_zh-CN --output_dir ./english2chinese
python 3.py --common_voice_dir ./ --lang en_sl
python 10.py --num_train_epochs 3 --output_dir "./sft-vqa"

# 护照 OCR 多模型对比脚本（在 Phi3-vision-Inference-on-Edge/ 目录内执行）
python scripts/test_qwen2vl_7b.py images/usa-passport.jpg
python scripts/test_qwen2vl_7b_awq.py images/usa-passport.jpg
python scripts/test_qwen2vl_2b.py images/usa-passport.jpg
python scripts/test_phi4mm.py images/usa-passport.jpg

# ONNX Runtime GenAI 边缘推理（在 Phi3-vision-Inference-on-Edge/ 目录内执行）
python3 1phi3v.py -m cuda-fp16
```

四个护照 OCR 脚本（[test_qwen2vl_7b.py](Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b.py)、[test_qwen2vl_7b_awq.py](Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_7b_awq.py)、[test_qwen2vl_2b.py](Phi3-vision-Inference-on-Edge/scripts/test_qwen2vl_2b.py)、[test_phi4mm.py](Phi3-vision-Inference-on-Edge/scripts/test_phi4mm.py)）会输出 3 次确定性运行结果与汇总统计；[1phi3v.py](Phi3-vision-Inference-on-Edge/1phi3v.py) 会交互提示输入图片路径与提示词：

```text
Loading model...
Image Path (leave empty if no image): /root/usa-passport.jpg
Loading image...
Prompt: ...
Processing image and prompt...
Generating response...
Inference Time: <n> seconds
```

### 某一步停下来时

| 看到的现象 | 处理方法 |
|---|---|
| 加载 `/root/phi35v-saved_models/best_model` 时报错 `Error loading model or processor:` | 从 `microsoft/Phi-3-vision-128k-instruct` 下载 `preprocessor_config.json`、`processing_phi3_v.py` 和 `image_processing_phi3_v.py` 放到模型保存目录 |
| Burberry 数据准备阶段输出 `Failed to download <image_url>:` | 源商品链接失效时的正常处理，脚本会自动跳过失败行并继续生成 `burberry_dataset.csv` |
| `SFT-Phi-4-mm` 触发 `AssertionError: Batch size must be divisible by the number of GPUs` | 将 `--batch_size` 设为 `num_gpus * --batch_size_per_gpu` 的整数倍 |
| `facebook/covost2` 找不到音频文件 | 本地下载并解压 Mozilla Common Voice Corpus 4 语料，通过 `--common_voice_dir` 传入目录路径 |
| Unsloth 训练 OOM 或多卡运行报错 | 将 `max_size_img` 限制为 `768`，保留 `remove_unused_columns = False`、`dataset_text_field = ""`、`dataset_kwargs = {"skip_prepare_dataset": True}` 与 `UnslothVisionDataCollator`；免费版 Unsloth 仅支持单 GPU |
| `1phi3v.py` 抛出 `FileNotFoundError: Image file not found:` | 在 `Image Path` 提示处输入存在的本地图片路径（例如 `images/usa-passport.jpg`） |
| 出现 `UserWarning: nvidia-ammo package is now deprecated and renamed as nvidia-modelopt` | 2024 年 6 月 vLLM FP8 量化路径的已知提示，改用 `nvidia-modelopt` |
| AWQ 或 `Phi-4-multimodal` 护照 OCR 返回 `USAGUPTA` 而非 `GUPTA` | 改用 `Qwen2-VL-7B` FP16（100% 准确率），或在后处理中调用 [Phi3-vision-Inference-on-Edge/](Phi3-vision-Inference-on-Edge/) 中的 `fix_mrz_country_code` |
| 微调后的模型能识别鞋类品牌但识别不出价格 | 传入包含价格信息的电商页面截图，而非纯商品单图 |

