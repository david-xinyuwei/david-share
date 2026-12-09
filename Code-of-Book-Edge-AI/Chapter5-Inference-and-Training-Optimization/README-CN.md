# 第 5 章 边缘端高效推理与性能优化

[![随书配套](https://img.shields.io/badge/%E9%9A%8F%E4%B9%A6%E9%85%8D%E5%A5%97-%E7%AC%AC5%E7%AB%A0%20%C2%B7%20%E6%9C%BA%E6%A2%B0%E5%B7%A5%E4%B8%9A%E5%87%BA%E7%89%88%E7%A4%BE%202026-0078D4)](../README-CN.md)
[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Qwen2.5--72B--Instruct%20%C2%B7%20Mistral--7B-0078D4)](#实现效果)
[![优化技术](https://img.shields.io/badge/%E4%BC%98%E5%8C%96%E6%8A%80%E6%9C%AF-LoRA%20%C2%B7%20ZeRO--3%20%C2%B7%20FSDP%20%C2%B7%20GaLore-0078D4)](#实现效果)
[![入库日期](https://img.shields.io/badge/%E5%85%A5%E5%BA%93%E6%97%A5%E6%9C%9F-2026--09--18-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-16%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

微调或部署大语言模型时，如果不先核算参数权重、激活值、KV 缓存与优化器状态的显存占比，也不配合参数高效微调、激活值检查点或分布式分片策略，训练与推理就会直接触发显存溢出（OOM）。本目录是[《边缘侧AI小模型训练、优化与部署》](../README-CN.md)（*Edge-Side AI: Training, Optimizing and Deploying Small Models*，机械工业出版社，2026，[MIT 许可证](../../LICENSE)）第 5 章《边缘端高效推理与性能优化》的配套目录，收录 9 个随书文件（4 个 Python 脚本、1 个 Shell 启动脚本、2 个 JSON 配置、1 个 YAML 配置与 1 份公式笔记）、[`requirements.txt`](requirements.txt)（9 个依赖包）以及 `projects/` 下 1 个完整项目副本。这些代码、配置与副本记录回答 4 个问题：

1. 第 5.1 与 5.3 节的显存估算公式如何量化训练激活值、LoRA 参数量，以及推理阶段的权重、KV 缓存与分组量化元数据开销？
2. 第 5.2.3 节如何组合 PEFT LoRA 秩递增、Activation Checkpointing 与 DeepSpeed ZeRO Stage 3 CPU offload 三项单机训练显存优化技术？
3. 第 5.2.4 节的 DeepSpeed ZeRO-3 与 Accelerate FSDP 两套方案如何配置 `Qwen/Qwen2.5-72B-Instruct` 的 4-bit QLoRA 分布式 DPO 训练，两者在关键配置上有哪些差异？
4. 随书完整项目副本 `LLM-Fine-Tuning-and-Alignment` 记录了怎样的 8 × H100 显存账、第 2 步分布式 DPO 实跑日志、LoRA 合并量化困惑度对比，以及 GaLore 全量微调实验结果？

四个问题的核验结果见[实现效果](#实现效果)，印刷版章节对照表与勘误见[书中代码清单与项目副本](#书中代码清单与项目副本)，复现命令见[操作步骤](#操作步骤)，离线测试覆盖范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

开始之前要知道 4 点：

- **快照日期与版本状态（截至 2026 年 9 月 18 日）。** 本章目录首次入库日期为 2026-09-18（副本标注 2026-09），原书实验的精确运行日期、Azure 区域与完整训练墙钟耗时未记录（仅副本 Part 8 FSDP 日志打印了第 2 步（共 10 步）耗时 `3.37s/it`）。[`requirements.txt`](requirements.txt) 列出 9 个未锁版本的包（`torch`、`transformers`、`datasets`、`peft`、`trl`、`bitsandbytes`、`accelerate`、`deepspeed`、`flash-attn`）。
- **硬件与离线边界。** 书中实验在 Azure GPU 虚拟机上完成（NVIDIA A100 80 GB / H100，见[全书配套代码目录的 README](../README-CN.md)；Part 8 DeepSpeed 运行于主机 `h1002gpu`，Part 5 GaLore 运行于单卡 H100）。本机运行 16 项离线单元测试仅需 Python 3 标准库，无需 GPU、网络或 Hugging Face 账号。
- **代码片段依赖与本地适配器前置。** [`5.2.3_peft_lora_rank_stepping.py`](5.2.3_peft_lora_rank_stepping.py) 与 [`5.2.3_activation_checkpointing.py`](5.2.3_activation_checkpointing.py) 假定调用方已加载 `model` 变量。两份 §5.2.4 分布式 DPO 脚本均依赖预先训练好的本地 SFT LoRA 适配器（[`5.2.4_distributed_dpo/deepspeed_dpo.py`](5.2.4_distributed_dpo/deepspeed_dpo.py) 读取 `./adapter/`，[`5.2.4_distributed_dpo/fsdp_qlora_dpo.py`](5.2.4_distributed_dpo/fsdp_qlora_dpo.py) 读取 `./SFT_LoRA/`）。
- **源文件中保持未改的已知差异。** §5.2.4 的文件名与 YAML 空格错误在随书文件中已经修正（`deepspeed_dpo.py`、`fsdp_qlora_dpo.py` 与 `num_processes: 2`）。另有 3 处原始差异保持原样未改，此处如实列出：（1）[`notes/5_memory_estimation_formulas.txt`](notes/5_memory_estimation_formulas.txt) 将 `70.6B × 2 = 141.2B` 字节写成 `≈ 122.5GiB`，按 $141.2 \times 10^9 / 1024^3$ 换算实为 `131.50 GiB`；（2）[`5.2.4_distributed_dpo/fsdp_qlora_dpo.py`](5.2.4_distributed_dpo/fsdp_qlora_dpo.py) 顶层使用 `torch.float16` 并配合 [`5.2.4_distributed_dpo/config_fsdp.yaml`](5.2.4_distributed_dpo/config_fsdp.yaml) 的 `mixed_precision: fp16`，但 `DPOConfig` 却传入 `bf16=True, fp16=False`，且 `config_fsdp.yaml` 保留 `fsdp_use_orig_params: False`（注释提示 `# 修正为true`）而脚本内插件设为 `use_orig_params=True`；（3）`deepspeed_dpo.py` 向 `DPOTrainer` 传递 `tokenizer=tokenizer`，而 `fsdp_qlora_dpo.py` 传递 `processing_class=tokenizer`。

## 实现效果

按工作的先后顺序，4 个结果：

1. [第 5.1 与 5.3 节显存估算公式](#结果-1第-51-与-53-节显存估算公式)：[`notes/5_memory_estimation_formulas.txt`](notes/5_memory_estimation_formulas.txt) 收录 10 条公式（§5.1 含 3 条：系数 34 与 5 的训练激活值公式及 `C_LoRA`；§5.3 含 7 条：系数 32 与 4 的推理激活值、KV 缓存与分组量化元数据公式），其中 70.6B BF16 权重占 141.2B 字节（原文写 `122.5GiB`，按二进制换算为 `131.50 GiB`）。
2. [第 5.2.3 节单机训练显存优化三件套](#结果-2第-523-节单机训练显存优化三件套)：3 个文件组合 PEFT LoRA 秩从 `r=8` 逐步提升至 `r=16`（`lora_alpha=32`、`target_modules=["q_proj", "v_proj"]`）、Hugging Face `model.gradient_checkpointing_enable()`，以及 DeepSpeed ZeRO Stage 3 参数与优化器双 CPU offload（`pin_memory: true`）。
3. [第 5.2.4 节 DeepSpeed ZeRO-3 与 Accelerate FSDP 分布式 DPO 配置](#结果-3第-524-节-deepspeed-zero-3-与-accelerate-fsdp-分布式-dpo-配置)：`5.2.4_distributed_dpo/` 下 5 个文件在 `mlabonne/orpo-dpo-mix-40k`（`test_size=0.01`、`set_seed(1234)`、`beta=0.1`、`max_steps=10`、`pad_token_id=151655`）上对 `Qwen/Qwen2.5-72B-Instruct` 执行 4-bit NF4 QLoRA 分布式 DPO，对照 DeepSpeed ZeRO-3（`bf16`、`flash_attention_2`、`gas=16`、`mseqlen=512`、`lr=1e-5`、100 MiB 通信桶 `104857600`、1 MiB 驻留阈值 `1048576`）与 Accelerate FSDP（`FULL_SHARD`、`num_processes: 2`、`eager`、`gas=1`、`mseqlen=32`、`lr=1e-6`）。
4. [随书项目副本的显存账、第 2 步训练日志与量化微调对比](#结果-4随书项目副本的显存账第-2-步训练日志与量化微调对比)：[`projects/LLM-Fine-Tuning-and-Alignment/`](projects/LLM-Fine-Tuning-and-Alignment/) 给出 70B DPO 在 8 × H100（共 640 GB 显存）上的显存账（策略模型 140 GB + 参考模型 140 GB = 280 GB，占 43.75%；16-bit AdamW 另占 280 GB，合计 560 GB，仅剩 80 GB），记录 DeepSpeed（`loss: 0.6914`）与 FSDP（`43,802` 样本、`210,534,400` 可训练参数、`loss: 0.6931`、`3.37s/it`、`logits/rejected: nan`）第 2 步（共 10 步）日志，对比 4 种 LoRA 合并量化策略的困惑度（不合并 `3.55` 至合并后 bitsandbytes 4-bit `4.33`），并记录单卡 H100 上 5 组 Mistral-7B GaLore 实验（rank 1024 峰值 `87 GB`，第 50 步 loss `0.825400`，第 100 步 `0.71`）。

数据来源：结果 1、结果 2 与结果 3 来自对 2026-09-18 入库的 9 个随书文件的静态核验、JSON/YAML 解析与离线隔离执行，由 [`tests/test_offline.py`](tests/test_offline.py) 校验并在 [`docs/TESTING_CN.md`](docs/TESTING_CN.md) 中说明；结果 4 来自 [`projects/LLM-Fine-Tuning-and-Alignment/`](projects/LLM-Fine-Tuning-and-Alignment/)（[`Deep-Learning/LLM-Fine-Tuning-and-Alignment`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/LLM-Fine-Tuning-and-Alignment) 的 2026-09 随书副本）中保存的 Part 5 与 Part 8 记录。

### 结果 1：第 5.1 与 5.3 节显存估算公式

[`notes/5_memory_estimation_formulas.txt`](notes/5_memory_estimation_formulas.txt) 完整保留了第 5.1 与 5.3 节以代码块排版的 10 条公式。

| 公式类别 | 对应小节 | 已核验的系数与表达式 |
|---|---|---|
| 训练激活值与 LoRA 参数量（3 条） | §5.1 | 单层激活值元素数 `(34 × 序列长度 × 批大小 × 隐藏层维度) + (5 × 注意力头数量 × 序列长度 × 批大小)`；半精度字节数再乘 `2`；`C_LoRA = L × r × (in_features + out_features)` |
| 推理权重与激活值显存（4 条） | §5.3 | 推理总显存 `= 模型参数 + 激活值 + KV 缓存`；`706 亿 (70.6B) × 2 字节 (BF16) = 141.2B` 字节（原文写 `≈ 122.5GiB`，精确换算为 `131.50 GiB`）；推理单层激活值 `2 × (32 × 序列长度 × 批大小 × 模型隐藏维度 + 4 × 注意力头数量 × 序列长度 × 批大小)` |
| KV 缓存与分组量化开销（3 条） | §5.3 | `KV 缓存显存占用 = 2 × L × B × H × S × D × bytes_per_element`；权重显存（GB）`= 参数量 × 位宽 (bit) ÷ 8`；分组元数据开销（GB）`= 参数量 (十亿) × 32 ÷ group_size ÷ 8` |

[`notes/5_memory_estimation_formulas.txt`](notes/5_memory_estimation_formulas.txt) 原文摘录：

```text
C_LoRA = L × r × (in_features + out_features)
模型所需显存 = 706亿(70.6B)×2字节(BF16)= 141.2B 字节≈ 122.5GiB
KV缓存显存占用 = 2 × L × B × H × S × D × bytes_per_element
```

局限：该文件为纯文本公式笔记而非可执行脚本；其中 `70.6B × 2 = 141.2B` 字节一行原文印作 `≈ 122.5GiB`，但将 `141.2 × 10^9` 除以 `1024^3` 实际得到 `131.50 GiB`。

### 结果 2：第 5.2.3 节单机训练显存优化三件套

第 5.2.3 节提供 3 个独立的单机显存压缩组件，用于在进入多卡分布式训练前先降低单卡占用。

| 优化技术（§5.2.3） | 对应文件 | 已核验的配置参数 |
|---|---|---|
| PEFT LoRA 秩逐步提升 | [`5.2.3_peft_lora_rank_stepping.py`](5.2.3_peft_lora_rank_stepping.py) | `TaskType.CAUSAL_LM`、`inference_mode=False`、`lora_alpha=32`、`target_modules=["q_proj", "v_proj"]`；先以 `r=8` 起步，再以 `r=16` 重新实例化 `get_peft_model` |
| 激活值检查点（Activation Checkpointing） | [`5.2.3_activation_checkpointing.py`](5.2.3_activation_checkpointing.py) | 在 Hugging Face 模型上直接调用 `model.gradient_checkpointing_enable()` 开启梯度检查点 |
| DeepSpeed ZeRO-3 CPU Offload | [`5.2.3_deepspeed_zero3_offload.json`](5.2.3_deepspeed_zero3_offload.json) | `zero_optimization.stage = 3`、`offload_param = {"device": "cpu", "pin_memory": true}`、`offload_optimizer = {"device": "cpu", "pin_memory": true}` |

[`5.2.3_deepspeed_zero3_offload.json`](5.2.3_deepspeed_zero3_offload.json) 原文：

```json
{
  "zero_optimization": {
    "stage": 3,
    "offload_param": {
      "device": "cpu",
      "pin_memory": true
    },
    "offload_optimizer": {
      "device": "cpu",
      "pin_memory": true
    }
  }
}
```

局限：本目录未保存 §5.2.3 的实测显存日志；两份 Python 代码均为嵌入片段，依赖调用方提供 `model` 实例，已在 [`tests/test_offline.py`](tests/test_offline.py) 中通过桩 `peft` 与 `model` 对象完成隔离校验。

### 结果 3：第 5.2.4 节 DeepSpeed ZeRO-3 与 Accelerate FSDP 分布式 DPO 配置

第 5.2.4 节给出面向 `Qwen/Qwen2.5-72B-Instruct` 的两套多卡 QLoRA DPO 完整配置，均使用 `mlabonne/orpo-dpo-mix-40k` 数据集（`train_test_split(test_size=0.01)`，99% 训练 / 1% 验证）、`set_seed(1234)`、`pad_token="<|image_pad|>"`、`pad_token_id=151655`、`padding_side='right'`、4-bit `nf4` 双量化、双适配器（可训练 `adapter_name="DPO"` + 冻结 `adapter_name="reference"`）、`beta=0.1`、`eval_steps=2`、`logging_steps=2`、`save_steps=5`、`max_steps=10`、`warmup_ratio=0.1`、`lr_scheduler_type="linear"` 与 `max_prompt_length=512`。

| 配置项（§5.2.4） | DeepSpeed ZeRO-3（[`deepspeed_dpo.py`](5.2.4_distributed_dpo/deepspeed_dpo.py) + [`deepspeed_config.json`](5.2.4_distributed_dpo/deepspeed_config.json)） | Accelerate FSDP（[`fsdp_qlora_dpo.py`](5.2.4_distributed_dpo/fsdp_qlora_dpo.py) + [`config_fsdp.yaml`](5.2.4_distributed_dpo/config_fsdp.yaml)） |
|---|---|---|
| 分布式策略与核心参数 | ZeRO Stage 3（`overlap_comm=true`、`contiguous_gradients=true`、`reduce_bucket_size=104857600` [100 MiB]、`stage3_prefetch_bucket_size=104857600`、`stage3_param_persistence_threshold=1048576` [1 MiB]） | FSDP `FULL_SHARD`、`TRANSFORMER_BASED_WRAP`、`BACKWARD_PRE`、`fsdp_cpu_ram_efficient_loading: true`、`SHARDED_STATE_DICT`、`num_machines: 1`、`num_processes: 2` |
| 精度与注意力实现 | `torch.bfloat16`、脚本与 JSON 均设 `bf16=True`、`attn_implementation='flash_attention_2'` | `torch.float16` + `model.to(torch.float16)` + YAML `mixed_precision: fp16`、`attn_implementation='eager'`；但 `DPOConfig` 写了 `bf16=True, fp16=False` |
| 批大小、序列长度与优化器 | `bs=1`、`gas=16`、`mseqlen=512`、`lr=1e-5`、`optim="adamw_torch"`、开启 `gradient_checkpointing_enable(use_reentrant=True)` | `bs=1`、`gas=1`、`mseqlen=32`、`lr=1e-6`、`optim="adamw_hf"`、`max_grad_norm=1.0`、`report_to="none"` |
| 适配器路径、输出与 Trainer 接口 | `sft_adapter="./adapter/"`、`output_dir="./DPO"`、`DPOTrainer(..., tokenizer=tokenizer)`，末尾调用 `trainer.save_model(output_dir)` | `sft_adapter="./SFT_LoRA/"`、`output_dir="/workspace/DPO_LoRA"`、`DPOTrainer(..., processing_class=tokenizer)`，未调用 `trainer.save_model` |
| 启动命令（[`run.sh`](5.2.4_distributed_dpo/run.sh)） | `deepspeed deepspeed_dpo.py` | `accelerate launch --config_file config_fsdp.yaml fsdp_qlora_dpo.py` |

局限：`fsdp_qlora_dpo.py` 顶部定义了未使用的局部变量 `lora_alpha = 16`、`lora_dropout = 0.0`、`lora_r = 4`（实际由已加载的 SFT 适配器配置决定），且存在 `torch.float16` / YAML `fp16` 与 `DPOConfig(bf16=True, fp16=False)` 混配，以及脚本 `use_orig_params=True` 与 `config_fsdp.yaml` 中 `fsdp_use_orig_params: False`（注释 `# 修正为true`）不一致的情况。离线测试在无 GPU 环境下校验语法、配置结构与两者的 `process(row)` 数据格式化函数。

### 结果 4：随书项目副本的显存账、第 2 步训练日志与量化微调对比

随书副本 [`projects/LLM-Fine-Tuning-and-Alignment/`](projects/LLM-Fine-Tuning-and-Alignment/) 保留了第 5 章引用的多卡显存测算、第 2 步分布式 DPO 日志、LoRA 合并量化对比及 GaLore 全量微调记录。

Part 8 给出 8 × H100（共 640 GB 显存）上训练 70B DPO 模型的显存账：策略模型约占 140 GB，参考模型约占 140 GB（合计 280 GB，占 43.75%）；16-bit AdamW 优化器状态另占 280 GB（合计 560 GB），仅剩 80 GB 供激活值与梯度使用。采用 `Qwen/Qwen2.5-72B-Instruct` 的 SFT LoRA 适配器（`r=16`、`lora_alpha=16`、`lora_dropout=0.05`、覆盖 7 个投影层、`adapter_model.safetensors` 大小 `842,289,128` 字节）后，Part 8 记录了两种后端第 2 步（共 10 步，20%）的训练日志：

```text
# DeepSpeed ZeRO-3 (host h1002gpu, step 2/10, 20%)
{'loss': 0.6914, 'grad_norm': 3.3615094645372428, 'learning_rate': 8.888888888888888e-06, 'rewards/chosen': 0.0, 'rewards/rejected': 0.0, 'rewards/accuracies': 0.0, 'rewards/margins': 0.0, 'logps/chosen': -536.0, 'logps/rejected': -532.0, 'logits/chosen': 0.1, 'logits/rejected': 0.0, 'epoch': 0.0}

# Accelerate FSDP (Num examples = 43,802, Trainable params = 210,534,400, 2/10 [00:07<00:26, 3.37s/it])
{'loss': 0.6931, 'grad_norm': 0.0, 'learning_rate': 8.888888888888888e-07, 'rewards/chosen': 0.0, 'rewards/rejected': 0.0, 'rewards/accuracies': 0.0, 'rewards/margins': 0.0, 'logps/chosen': 0.0, 'logps/rejected': 0.0, 'logits/chosen': 0.1, 'logits/rejected': nan, 'epoch': 0.0}
```

Part 5 对比了 4 种 LoRA/QLoRA 适配器合并与量化部署策略的困惑度（Perplexity, PPL）：

| 适配器部署策略（Part 5） | 做法 | 困惑度（PPL） |
|---|---|---:|
| 不合并适配器 | 4-bit 基座模型 + 16-bit 适配器 | 3.55 |
| 合并且不量化 | 合并后保持 16-bit 权重 | 3.60 |
| 合并后 AWQ 量化 | 合并 -> 16-bit -> AWQ 4-bit | 3.88 |
| 合并后 bitsandbytes 量化 | 合并 -> bitsandbytes 4-bit（不推荐） | 4.33 |

Part 5 还记录了单卡 H100 上使用 GaLore 对 Mistral-7B（`7,241,732,096` 个可训练参数）在 `openassistant-guanaco` 上全量微调的 5 组实验（Mistral-7B BS=8 显存参考：`galore_adamw_8bit_layerwise` 约 `22.5 GB`，`galore_adamw_8bit` 在 rank 128 约 `30 GB`、rank 512 约 `35 GB`）：

| 实验编号（Part 5） | Batch size | 学习率 | 优化器 | Rank 与记录结果 |
|---|---:|---:|---|---|
| 1 | 128 | `1e-5` | `galore_adamw_8bit_layerwise` | rank 512；损失曲线不理想 |
| 2 | 64 | `2e-5` | `galore_adamw_8bit_layerwise` | rank 512；略有改善但仍不理想 |
| 3 | 128 | `1e-5` | `galore_adamw_8bit` | rank 512；训练曲线理想 |
| 4 | 128 | `1e-5` | `galore_adamw_8bit` | rank 1024；峰值显存 `87 GB` 未 OOM，第 50 步 loss `0.825400`、第 100 步 `0.71`，但验证集过拟合 |
| 5 | 128 | `1e-6` | `galore_adamw` | rank 1024、`weight_decay=0.05`、`warmup_ratio=0.2`；效果最佳，缓解过拟合 |

局限：副本中分布式 DPO 日志仅截取至第 2 步（共 10 步，20%），未保存完整收敛日志；FSDP 实跑日志对应的总批大小为 `1`（Part 8 紧邻日志的配置片段显示 `num_processes: 1`），且日志中出现了 `logits/rejected: nan` 与 `grad_norm: 0.0`；Part 5 的 4 策略 PPL 表未写明测试模型与数据集，副本内图片仍指向原仓库目录。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 把 §5.2.3 的单机片段（LoRA 秩逐步提升、激活值检查点、ZeRO-3 CPU offload）嵌入自己的训练脚本（第 2 步） | 未记录 | 未记录：本目录没有保存 §5.2.3 的日志 | 无价格：VM 规格未记录 |
| §5.2.4 两份脚本里的数据准备：加载 `mlabonne/orpo-dpo-mix-40k`，用 `test_size=0.01` 按 99% / 1% 切分，再用 `process(row)` 格式化 | 未记录；它在各自的 DPO 脚本里、训练开始前执行 | 未记录：FSDP 日志只给出结果 `Num examples = 43,802` | 无价格：VM 规格未记录 |
| §5.2.4 用 DeepSpeed ZeRO-3 对 `Qwen/Qwen2.5-72B-Instruct` 做 4-bit QLoRA DPO，`max_steps=10`（副本 Part 8，命令 `deepspeed fsdp+QLoRA_deepspeed.py`） | 主机 `h1002gpu`，取自启动命令的 Shell 提示符；GPU 型号、GPU 数量和 VM 规格未记录 | 未记录：日志停在 20%（10 步中的第 2 步），没有打印时间 | 无价格：VM 规格未记录 |
| §5.2.4 用 Accelerate FSDP 对 `Qwen/Qwen2.5-72B-Instruct` 做 4-bit QLoRA DPO，`max_steps=10`（副本 Part 8，命令 `accelerate launch --config_file config_fsdp.yaml fsdp+QLoRA.py`） | 未记录：启动命令没有显示主机，该页其他提示符写的是 `YOUR-VM`；GPU 型号和 VM 规格未记录 | 10 步中的前 2 步用了 7 秒，速率 `3.37s/it`（`2/10 [00:07<00:26, 3.37s/it]`）；日志到此为止，整次训练的耗时未记录 | 无价格：VM 规格未记录 |
| 副本 Part 5：4 种适配器合并与量化策略的困惑度对比 | 未记录 | 未记录 | 无价格：VM 规格未记录 |
| 副本 Part 5：在 `openassistant-guanaco` 上对 Mistral-7B 做 5 组 GaLore 全量微调 | 1 块 H100（该页写的是“单 H100”）；VM 规格未记录 | 本目录未记录：该页的训练截图存放在本目录之外 | 无价格：VM 规格未记录 |
| 离线测试（第 1 步） | 本机；实测环境为 Windows、Python 3.13.17 | 不到 1 秒：`Ran 16 tests in 0.030s`，墙钟时间 0.2 秒 | 无 Azure 费用 |

数据来源：本目录记录的唯一耗时是 [`projects/LLM-Fine-Tuning-and-Alignment/README-CN.md`](projects/LLM-Fine-Tuning-and-Alignment/README-CN.md) 中 Part 8 FSDP 日志的进度条；其中的 `00:26` 是进度条对剩余 8 步的估计，不是实测时间。同一页里，主机 `h1002gpu` 取自 DeepSpeed 启动命令的提示符，`Num examples = 43,802` 取自 FSDP 日志，“单 H100”取自 Part 5 的 GaLore 实验。本章的脚本、配置、公式笔记和该页其余部分，都没有记录其他耗时、GPU 数量或 VM 规格。离线测试的耗时是 2026 年 12 月 8 日运行第 1 步命令时测得的。所有行都没有价格：本目录写了 GPU 型号，但没有写 Azure VM 规格和区域，因此用不上 Azure Retail Prices API 的目录价（Linux 按需付费，2026 年 12 月 8 日读取）。表中不含模型、数据集和适配器的下载、模型加载、评估、存储、网络和虚拟机空闲时间，本目录没有记录这些。

## 书中代码清单与项目副本

全部 9 个随书代码、配置与公式文件保持印刷版路径（含下文列出的 2 处文件名修正）：

| 章节 | 文件 | 说明 |
|---|---|---|
| 5.1/5.3 | [`notes/5_memory_estimation_formulas.txt`](notes/5_memory_estimation_formulas.txt) | 训练激活值与推理显存的估算公式 |
| 5.2.3 | [`5.2.3_peft_lora_rank_stepping.py`](5.2.3_peft_lora_rank_stepping.py) | PEFT 起步（`r=8`）与 rank 逐步提升（`r=16`） |
| 5.2.3 | [`5.2.3_activation_checkpointing.py`](5.2.3_activation_checkpointing.py) | 开启 Activation Checkpointing |
| 5.2.3 | [`5.2.3_deepspeed_zero3_offload.json`](5.2.3_deepspeed_zero3_offload.json) | DeepSpeed ZeRO Stage 3 + CPU offload 配置 |
| 5.2.4 | [`5.2.4_distributed_dpo/deepspeed_config.json`](5.2.4_distributed_dpo/deepspeed_config.json) | DeepSpeed ZeRO-3 训练配置（`deepspeed_config.json`） |
| 5.2.4 | [`5.2.4_distributed_dpo/deepspeed_dpo.py`](5.2.4_distributed_dpo/deepspeed_dpo.py) | Qwen2.5-72B + QLoRA + DeepSpeed ZeRO-3 的 DPO 训练脚本 |
| 5.2.4 | [`5.2.4_distributed_dpo/config_fsdp.yaml`](5.2.4_distributed_dpo/config_fsdp.yaml) | Accelerate FSDP 配置（`config_fsdp.yaml`） |
| 5.2.4 | [`5.2.4_distributed_dpo/fsdp_qlora_dpo.py`](5.2.4_distributed_dpo/fsdp_qlora_dpo.py) | Qwen2.5-72B + QLoRA + FSDP 的 DPO 训练脚本 |
| 5.2.4 | [`5.2.4_distributed_dpo/run.sh`](5.2.4_distributed_dpo/run.sh) | 两种分布式训练的启动命令 |

第 5 章引用的完整 `david-share` 项目副本（保存在 `projects/` 下，快照日期 2026-09；图片链接指向原目录）：

| 目录 | 对应章节 | 内容 | 原始位置 |
|---|---|---|---|
| [`projects/LLM-Fine-Tuning-and-Alignment/`](projects/LLM-Fine-Tuning-and-Alignment/) | §5.2.4 | DeepSpeed ZeRO-3 与 FSDP 分布式 DPO 训练、LoRA 合并量化与 GaLore 的完整说明 | [`Deep-Learning/LLM-Fine-Tuning-and-Alignment`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/LLM-Fine-Tuning-and-Alignment) |

与印刷版的差异说明：

- §5.2.4 `config_fsdp.yaml`：书中 `num_processes:2` 缺少冒号后的空格（非法 YAML），已修正为 `num_processes: 2`。
- §5.2.4：书中文件名 `deepspeed.py` 会与 `deepspeed` 包同名导致导入冲突，此处改名为 `deepspeed_dpo.py`；`fsdp+QLoRA.py` 改名为 `fsdp_qlora_dpo.py`，[`5.2.4_distributed_dpo/run.sh`](5.2.4_distributed_dpo/run.sh) 中给出对应命令。

## 操作步骤

以下步骤先在本机运行离线测试，再说明如何安装依赖并运行单机显存优化片段与多卡分布式 DPO 脚本。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本章目录并运行 16 项离线单元测试 | `git clone`、`python -m unittest discover -s tests -v` | 数秒 |
| 2 | NVIDIA GPU 虚拟机 | 安装 9 个 Python 依赖包，并将 §5.2.3 片段嵌入已有模型训练脚本 | `pip install -r requirements.txt` | 未记录 |
| 3 | 多卡 NVIDIA GPU 虚拟机 | 使用 DeepSpeed ZeRO-3 或 Accelerate FSDP 启动 §5.2.4 分布式 DPO 训练 | `cd 5.2.4_distributed_dpo`、`deepspeed deepspeed_dpo.py` 或 `accelerate launch --config_file config_fsdp.yaml fsdp_qlora_dpo.py` | 未记录（Part 8 FSDP 日志在 10 步中的第 2 步显示速率 `3.37s/it`） |

前提条件：

- **离线检查（第 1 步）。** 仅需 Python 3 标准库，不需要 GPU、网络或 Hugging Face 账号。
- **GPU 训练环境（第 2、3 步）。** 一台带匹配 CUDA 工具链的 Linux NVIDIA GPU 虚拟机，用于编译或安装 `torch` 与 `flash-attn`（书中实验使用 Azure A100 80 GB / H100，见[全书配套代码目录的 README](../README-CN.md)；Part 8 DeepSpeed 运行于 `h1002gpu`）。
- **模型、数据集与 SFT LoRA 适配器（第 3 步）。** 可访问 Hugging Face Hub 下载 `Qwen/Qwen2.5-72B-Instruct` 与 `mlabonne/orpo-dpo-mix-40k`，并提前准备 SFT LoRA 适配器目录（`deepspeed_dpo.py` 使用 `./adapter/`，`fsdp_qlora_dpo.py` 使用 `./SFT_LoRA/`），同时确保 `/workspace/DPO_LoRA` 可写或修改 `output_dir`。
- **随书项目副本参考。** 打开 [`projects/LLM-Fine-Tuning-and-Alignment/`](projects/LLM-Fine-Tuning-and-Alignment/) 查看 Part 5 的 GaLore/LoRA 详细记录以及 Part 8 的 `adapter_config.json` 与日志解析。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book-Edge-AI/Chapter5-Inference-and-Training-Optimization
cd Code-of-Book-Edge-AI/Chapter5-Inference-and-Training-Optimization
python -m unittest discover -s tests -v
```

最后一条命令不依赖 GPU 或网络，结束输出为：

```text
Ran 16 tests in <n>s

OK
```

### 2. 安装依赖并应用第 5.2.3 节单机显存优化

```bash
pip install -r requirements.txt
```

将 [`5.2.3_peft_lora_rank_stepping.py`](5.2.3_peft_lora_rank_stepping.py)（`r=8` -> `r=16`、`lora_alpha=32`、`target_modules=["q_proj", "v_proj"]`）与 [`5.2.3_activation_checkpointing.py`](5.2.3_activation_checkpointing.py)（`model.gradient_checkpointing_enable()`）嵌入已经加载好 Hugging Face 因果语言模型 `model` 的训练脚本中；当需要将参数与优化器状态卸载到主机内存时，在 `TrainingArguments(deepspeed=...)` 或 `deepspeed` 命令行中指定 [`5.2.3_deepspeed_zero3_offload.json`](5.2.3_deepspeed_zero3_offload.json)。

### 3. 运行第 5.2.4 节分布式 DPO 训练

进入 `5.2.4_distributed_dpo/` 目录（DeepSpeed 需就绪 `./adapter/`，FSDP 需就绪 `./SFT_LoRA/`），执行 [`5.2.4_distributed_dpo/run.sh`](5.2.4_distributed_dpo/run.sh) 中的任一启动命令：

```bash
cd 5.2.4_distributed_dpo
deepspeed deepspeed_dpo.py
accelerate launch --config_file config_fsdp.yaml fsdp_qlora_dpo.py
```

参考 2026-09 副本（Part 8），正常运行后每 2 步打印一次 TRL 指标字典（`logging_steps=2`、`max_steps=10`），例如 DeepSpeed ZeRO-3 下的 `'loss': 0.6914, 'grad_norm': 3.3615094645372428`，并每 5 步保存一次检查点（`save_steps=5`）。

### 某一步停下来时

| 报错或现象 | 处理方法 |
|---|---|
| [`5.2.3_peft_lora_rank_stepping.py`](5.2.3_peft_lora_rank_stepping.py) 或 [`5.2.3_activation_checkpointing.py`](5.2.3_activation_checkpointing.py) 报 `NameError: name 'model' is not defined` | 这两个文件为书中的片段示例，先在调用作用域加载 Hugging Face 因果语言模型并赋值给 `model` |
| 按印刷版文件名运行 `deepspeed.py` 时出现导入冲突或 `AttributeError` | 改用 [`5.2.4_distributed_dpo/deepspeed_dpo.py`](5.2.4_distributed_dpo/deepspeed_dpo.py)，避免脚本名遮蔽 `deepspeed` 包 |
| 解析 `config_fsdp.yaml` 时因 `num_processes:2` 报 YAML 语法错 | 使用仓库中的 [`5.2.4_distributed_dpo/config_fsdp.yaml`](5.2.4_distributed_dpo/config_fsdp.yaml)，已补全空格为 `num_processes: 2` |
| 运行 [`5.2.4_distributed_dpo/deepspeed_dpo.py`](5.2.4_distributed_dpo/deepspeed_dpo.py) 时 FlashAttention 编译或运行失败 | 按脚本注释把 `attn_implementation` 从 `'flash_attention_2'` 改为 `'sdpa'` 或 `'eager'` |
| 72B DPO 训练触发 CUDA 显存溢出（OOM） | 按 `deepspeed_dpo.py` 注释调小 `bs`、`gas` 或 `mseqlen`，或启用 [`5.2.3_deepspeed_zero3_offload.json`](5.2.3_deepspeed_zero3_offload.json) 的 ZeRO-3 CPU offload |
| 加载 `./adapter/` 或 `./SFT_LoRA/` 报 `HFValidationError` 或 `OSError` | 将 `sft_adapter` 指向已基于 `Qwen/Qwen2.5-72B-Instruct` 微调好的本地 SFT LoRA 目录或 Hugging Face 仓库 ID |
| [`5.2.4_distributed_dpo/fsdp_qlora_dpo.py`](5.2.4_distributed_dpo/fsdp_qlora_dpo.py) 日志出现 `logits/rejected: nan` 或 `grad_norm: 0.0` | 统一 `compute_dtype`、`config_fsdp.yaml` 与 `DPOConfig` 的精度配置（在 A100/H100 上统一使用 `bf16`，避免 `float16` 与 `bf16=True` 混配），并将 `config_fsdp.yaml` 的 `fsdp_use_orig_params` 改为 `true` |
| 报 `TypeError: DPOTrainer.__init__() got an unexpected keyword argument 'tokenizer'`（或 `'processing_class'`） | 按本机 `trl` 版本对齐参数名：旧版 `trl` 用 `tokenizer=tokenizer`（`deepspeed_dpo.py`），新版 `trl` 用 `processing_class=tokenizer`（`fsdp_qlora_dpo.py`） |
| 出现警告 `The following columns in the evaluation set don't have a corresponding argument in FullyShardedDataParallel.forward and have been ignored` | 按提示可安全忽略，`DPOTrainer` 在评估阶段自动忽略原始数据集中未使用的列（如 `source`、`question`） |
