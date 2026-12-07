# Padding-Free 训练实践经验

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

随着大语言模型（例如 Meta 的 Llama 和 OpenAI 的 GPT 系列）在生产和研究中广泛应用，如何有效利用昂贵的 GPU 资源、提高训练效率，已经成为关键问题。目前，微调语言模型主要有三种 batch 处理策略：padding、packing 和 padding-free。本文围绕 padding-free 实践，给出详细分析、实践经验、对比数据和重要注意事项，帮助你更深入地理解并高效应用 padding-free 技术。

下表是这三种方法的简要对比：

| 方法 | 需要 padding token | 拼接不同序列 | 交叉污染风险 | 复杂度 |
| ------------ | ------------------- | ------------------------------------------------- | ----------------------------- | ---------------------------------- |
| Padding | 是 | 否 | 无 | 简单，但效率低 |
| Packing | 否 | 是（多个序列合并在一起） | 有，需要额外的防护措施 | 复杂，难度更高 |
| Padding-free | 否 | 否（各序列相互独立，但连续存放） | 无风险 | 相对简单，效率高 |

代码实现见最后一节。

------


## 在 Azure 上运行

本项目的所有实验都在 **Azure GPU VM** 上完成。

| 项目 | 详情 |
|---|---|
| **Azure VM** | [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) |
| **GPU** | NVIDIA H100 NVL 94GB |


## 1. Padding

用传统的 padding 方法训练时：

- 每个 batch 包含多条输入序列。
- 每条序列的长度必须相同；较短的序列要用特殊 token（“padding token”）补齐。
- 示例：

```
[Sequence 1]: A, B, C, _, _
[Sequence 2]: D, E, F, G, H
```



序列 1 只有三个真实 token，所以要在末尾补两个 padding token（`_`），才能和序列 2 一样长。

问题：处理这些无意义的 padding token 会浪费计算资源。

### 为什么需要 padding？

目前，GPU 并行计算要求同一个 batch 的数据具有统一的张量维度，原因如下：

- GPU 只有在形状统一的数据张量上，才能高效地执行并行运算。
- 训练时在 GPU 上按 batch 处理数据，以提高并行度和速度。因此，同一个 batch 里的序列必须长度一致，这只能靠 padding 来实现。

总结一下：

> Padding 本身并不是我们想要的，而是 GPU 硬件并行计算的要求。padding token 是人为加入、只用于对齐的无用数据，因此是一种浪费。

虽然 attention 计算和 loss 计算会把 padding token mask 掉，但 padding token 仍然占用计算资源。举个例子：

```
Sentence A: ["today’s weather is nice"]
Sentence B: ["I"]
```



组成 batch 之后：

```
Batch:
[
  ["today", "weather", "is", "nice"],
  ["I", "PAD", "PAD", "PAD"]
]
```



这些 `PAD` token 虽然不会直接影响 attention 或 loss，但仍然会消耗：

- **计算资源：** GPU 会对所有位置执行运算。
- **内存/显存资源：** 需要存储 embedding 和临时的 attention 矩阵。

因此，padding 会降低效率。

------

## 2. Packing

使用 packing 时：

- 在每个 batch 内，把较短的序列拼接成一条长序列，充分利用 batch 的容量。
- 例如，把三条短序列（[3 个 token]、[2 个 token]、[4 个 token]）打包进最大长度为 10 个 token 的 batch，结果如下：

```
A1 A2 A3 B1 B2 C1 C2 C3 C4
```



这样不需要 padding token，计算资源得到充分利用。

Packing 的问题：

- 拼接可能导致序列之间意外地相互影响，这就是“交叉污染”。
- 为了避免交叉污染，需要复杂的 mask 机制（例如 block-diagonal masking），实现起来往往很繁琐。
- 很多框架里朴素的 packing 实现，如果不做专门处理，可能会损失精度；它们主要适合边界清晰的序列（例如 chat template）。

### 什么是交叉污染：

假设有两个训练样本：

- 样本 A：["北京天气怎么样？"]
- 样本 B：["上海有哪些著名景点？"]

理想情况下，训练时每个样本相互独立：

```
[A: Beijing weather context], [B: Shanghai attractions context]
```



但 packing 会把它们合并在一起：

```
[Beijing’s weather context; Shanghai attractions context]
```



如果使用朴素的从左到右 attention，又没有正确设置 mask，序列之间就会意外地相互影响，造成训练污染，损害模型性能（泛化能力下降）。

------

## 3. Padding-Free

Padding-free 是最近提出的一种较新策略。它和 packing 一样，把序列紧凑地排在一起，不加任何 padding。两者的主要区别在于：padding-free 用辅助数组（例如 `cu_seqlens`）显式记录序列边界，并配合高效的 attention 算法（例如 FlashAttention 2）。这样就完全避免了交叉污染。

- Packing 把各条独立的序列合并成一条长序列，需要额外的复杂 mask 来防止污染。
- Padding-free 把序列连续展平，但各条序列仍然相互独立，边界清晰，由先进的 attention 机制自动处理。

### Padding-free 的关键机制：

- 把变长序列展平成一个连续的张量。
- 用一个单独的数组（`cu_seqlens`）记录准确的边界索引。
- FlashAttention 这类先进的 attention 机制原生支持借助 `cu_seqlens` 处理变长序列，既能发挥 GPU 的并行效率，又不会在 padding token 上浪费计算。

### FlashAttention 在 padding-free 中的作用：

- **原生支持变长序列：** 接受连续展平的张量和 `cu_seqlens`。
- **隔离序列边界：** 自动防止交叉污染。
- **效率更高：** 没有 padding 开销；不需要传统的 attention mask，内存需求也更低。

### Padding-free 的 attention 计算示意：

假设有两条序列，`cu_seqlens = [0, 4, 9]`：

```
tokens：[Beijing, weather, how, Shanghai, famous, attractions, etc.]
Seq A: tokens[0:4], Seq B: tokens[4:9]
```



FlashAttention 会自动保证 attention 只在每条序列内部计算，彻底避免交叉污染。

**目前常见的 padding-free 实现：**

- Hugging Face 的 TRL 框架基于 FlashAttention 提供 padding-free 支持。
- NVIDIA 的优化 kernel 支持 FlashAttention/padding-free。
- 本文重点展示 TRL+FlashAttention 组合的实践。

------

## 4. Padding-free 的优势场景：

只有 batch size 大于 1 时，padding-free 的优势才会明显体现出来：

- **Batch size = 1：** 本来就不需要 padding，padding-free 没有任何收益。
- **Batch size > 1：** 序列长度各不相同，会带来大量 padding 开销，padding-free 能完全消除这部分开销。
- **GPU 显存容量更大、速度更快**：显存带宽越高，每个设备上的 batch 处理得越快。H100 和 H200 的 TFlops 相同，但 H200 的显存速度比 H100 高得多。

视觉语言模型（VLM）是否适合用 padding-free，主要取决于文本模态：

| 类型 | 典型场景 | 建议 | 适用程度 |
| ----------------- | ------------------------------------------------------------ | ---------------------------------------- | --------------- |
| 适合 VLM | VQA 任务、对话、图像描述（文本长度不一，padding 会浪费资源）。 | 推荐使用 padding-free | 非常适合 |
| 不太适合 | 图像分类任务，或文本短且长度固定的场景（padding 浪费可以忽略）。 | Padding-free 用处不大，不推荐 | 不太适合 |

VLM 训练时，视觉特征是定长的，文本输入是变长的。所以在处理变长的文本模态时，padding-free 能明显减少 GPU 的浪费。

------

## 5. 代码实现与效率对比

### 效率对比（packing vs padding vs padding-free）：

| 方法 | 已完成步数 | 总步数 | 已用时间 | 预计剩余时间 | 速度（it/s） | Epoch 完成度 % |
| ------------ | --------------- | ----------- | --------- | -------------- | ------------ | ------------------ |
| packing | 3 | 129 | 1m55s | 4h2m20s | 0.01 | ~2% |
| padding | 3 | 235 | 1m18s | 5h4m00s | 0.01 | ~1% |
| padding-free | 30 | 235 | 22m41s | 2h46m7s | 0.02 | ~12% |

Padding-free 的训练速度明显快于 padding/packing。

```
import torch, os, multiprocessing
from datasets import load_dataset
from peft import LoraConfig, prepare_model_for_kbit_training
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    set_seed
)
from trl import SFTTrainer, SFTConfig
set_seed(1234)

compute_dtype = torch.bfloat16
attn_implementation = 'flash_attention_2'

def fine_tune(batch_method):
  model_name = "meta-llama/Llama-3.1-8B"
  tokenizer = AutoTokenizer.from_pretrained(model_name)
  tokenizer.pad_token = "<|finetune_right_pad_id|>"
  tokenizer.pad_token_id = 128004
  tokenizer.padding_side = 'right'

  ds_train = load_dataset("allenai/tulu-3-sft-mixture", split="train[:120000]")

  # Apply the chat template from TULU's tokenizer
  tokenizer_name_chat_template = "allenai/Llama-3.1-Tulu-3-8B"
  tokenizer_chat = AutoTokenizer.from_pretrained(tokenizer_name_chat_template)
  def process(row):
      row["text"] = tokenizer_chat.apply_chat_template(row["messages"], tokenize=False, add_generation_prompt=False)
      return row

  ds_train = ds_train.map(
      process,
      num_proc= multiprocessing.cpu_count(),
      load_from_cache_file=False,
  )

  print(ds_train[0]['text'])

  ds_train = ds_train.remove_columns(["messages"])

  model = AutoModelForCausalLM.from_pretrained(
            model_name, device_map={"": 0}, torch_dtype=compute_dtype, attn_implementation=attn_implementation
  )
  model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':True})


  peft_config = LoraConfig(
          lora_alpha=16,
          lora_dropout=0.05,
          r=16,
          bias="none",
          task_type="CAUSAL_LM",
          target_modules= ['k_proj', 'q_proj', 'v_proj', 'o_proj', "gate_proj", "down_proj", "up_proj"],
          modules_to_save = ["embed_tokens", "lm_head"]
  )


  if batch_method == "padding_free":
    packing = False
    padding_free = True
    output_dir = "./sft_padding_free/"
  elif batch_method == "packing":
    packing = True
    padding_free = False
    output_dir = "./sft_packing/"
  else:
    packing = False
    padding_free = False
    output_dir = "./sft_padding/"



  training_arguments = SFTConfig(
          output_dir=output_dir,
          optim="paged_adamw_8bit",
          per_device_train_batch_size=4,
          gradient_accumulation_steps=32,
          
          log_level="debug",
          save_strategy="epoch",
          logging_steps=25,
          learning_rate=1e-4,
          bf16 = True,
          num_train_epochs=1,
          warmup_ratio=0.01,
          lr_scheduler_type="linear",
          dataset_text_field="text",
          max_seq_length=1024,
          packing=packing,
          padding_free=padding_free,
          report_to="none"
  )

  trainer = SFTTrainer(
          model=model,
          train_dataset=ds_train,
          peft_config=peft_config,
          processing_class=tokenizer,
          args=training_arguments,
  )

  #--code by Unsloth: https://colab.research.google.com/drive/1Ys44kVvmeZtnICzWz0xgpRnrIOjZAuxp?usp=sharing#scrollTo=pCqnaKmlO1U9

  gpu_stats = torch.cuda.get_device_properties(0)
  start_gpu_memory = round(torch.cuda.max_memory_reserved() / 1024 / 1024 / 1024, 3)
  max_memory = round(gpu_stats.total_memory / 1024 / 1024 / 1024, 3)
  print(f"GPU = {gpu_stats.name}. Max memory = {max_memory} GB.")
  print(f"{start_gpu_memory} GB of memory reserved.")

  trainer_ = trainer.train()


  used_memory = round(torch.cuda.max_memory_reserved() / 1024 / 1024 / 1024, 3)
  used_memory_for_trainer= round(used_memory - start_gpu_memory, 3)
  used_percentage = round(used_memory         /max_memory*100, 3)
  trainer_percentage = round(used_memory_for_trainer/max_memory*100, 3)
  print(f"{trainer_.metrics['train_runtime']} seconds used for training.")
  print(f"{round(trainer_.metrics['train_runtime']/60, 2)} minutes used for training.")
  print(f"Peak reserved memory = {used_memory} GB.")
  print(f"Peak reserved memory for training = {used_memory_for_trainer} GB.")
  print(f"Peak reserved memory % of max memory = {used_percentage} %.")
  print(f"Peak reserved memory for training % of max memory = {trainer_percentage} %.")
  print("-----")
  #----
```

**packing：**

```
fine_tune("packing")
```

```
Using auto half precision backend
No label_names provided for model class `PeftModelForCausalLM`. Since `PeftModel` hides base models input arguments, if label_names is not given, label_names can't be set automatically within `Trainer`. Note that empty label_names list will be used instead.
Currently training with a batch size of: 4
skipped Embedding(128256, 4096): 501.0M params
bitsandbytes: will optimize Embedding(128256, 4096) in fp32
skipped Embedding(128256, 4096): 1002.0M params
bitsandbytes: will optimize Embedding(128256, 4096) in fp32
skipped: 1002.0M params
***** Running training *****
  Num examples = 65,934
  Num Epochs = 1
  Instantaneous batch size per device = 4
  Total train batch size (w. parallel, distributed & accumulation) = 512
  Gradient Accumulation steps = 128
  Total optimization steps = 129
  Number of trainable parameters = 1,092,616,192
GPU = NVIDIA H100 NVL. Max memory = 93.115 GB.
17.074 GB of memory reserved.
`use_cache=True` is incompatible with gradient checkpointing. Setting `use_cache=False`.
```

 [ 3/129 01:55 < 4:02:20, 0.01 it/s, Epoch 0.02/1]

**padding：**

```
fine_tune("padding")
```

```
Using auto half precision backend
No label_names provided for model class `PeftModelForCausalLM`. Since `PeftModel` hides base models input arguments, if label_names is not given, label_names can't be set automatically within `Trainer`. Note that empty label_names list will be used instead.
Currently training with a batch size of: 4
The following columns in the Training set don't have a corresponding argument in `PeftModelForCausalLM.forward` and have been ignored: source, text, id. If source, text, id are not expected by `PeftModelForCausalLM.forward`,  you can safely ignore this message.
skipped Embedding(128256, 4096): 501.0M params
bitsandbytes: will optimize Embedding(128256, 4096) in fp32
skipped Embedding(128256, 4096): 1002.0M params
bitsandbytes: will optimize Embedding(128256, 4096) in fp32
skipped: 1002.0M params
***** Running training *****
  Num examples = 120,000
  Num Epochs = 1
  Instantaneous batch size per device = 4
  Total train batch size (w. parallel, distributed & accumulation) = 512
  Gradient Accumulation steps = 128
  Total optimization steps = 235
  Number of trainable parameters = 1,092,616,192
GPU = NVIDIA H100 NVL. Max memory = 93.115 GB.
17.074 GB of memory reserved.
`use_cache=True` is incompatible with gradient checkpointing. Setting `use_cache=False`.
```

[ 3/235 01:18 < 5:04:00, 0.01 it/s, Epoch 0.01/1]

**padding_free：**

```
fine_tune("padding_free")
```

```
Using auto half precision backend
No label_names provided for model class `PeftModelForCausalLM`. Since `PeftModel` hides base models input arguments, if label_names is not given, label_names can't be set automatically within `Trainer`. Note that empty label_names list will be used instead.
Currently training with a batch size of: 4
The following columns in the Training set don't have a corresponding argument in `PeftModelForCausalLM.forward` and have been ignored: text, source, id. If text, source, id are not expected by `PeftModelForCausalLM.forward`,  you can safely ignore this message.
skipped Embedding(128256, 4096): 501.0M params
bitsandbytes: will optimize Embedding(128256, 4096) in fp32
skipped Embedding(128256, 4096): 1002.0M params
bitsandbytes: will optimize Embedding(128256, 4096) in fp32
skipped: 1002.0M params
***** Running training *****
  Num examples = 120,000
  Num Epochs = 1
  Instantaneous batch size per device = 4
  Total train batch size (w. parallel, distributed & accumulation) = 512
  Gradient Accumulation steps = 128
  Total optimization steps = 235
  Number of trainable parameters = 1,092,616,192
GPU = NVIDIA H100 NVL. Max memory = 93.115 GB.
17.074 GB of memory reserved.
`use_cache=True` is incompatible with gradient checkpointing. Setting `use_cache=False`.
```

 [ 30/235 22:41 < 2:46:07, 0.02 it/s, Epoch 0.12/1]

**总结：**
Padding-free 训练利用了 GPU 的先进能力，显著减少了 padding 带来的计算开销。当 batch size > 1 且输入是变长文本时，强烈推荐使用 padding-free，以提高效率、节省资源。
