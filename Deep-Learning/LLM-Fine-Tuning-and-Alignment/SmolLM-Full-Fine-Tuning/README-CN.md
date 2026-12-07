# SmolLM 全参数微调

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

Hugging Face 推出了一个小模型系列：SmolLM，包括 135M、360M 和 1.7B 参数的版本。

![图片](images/wx-f028292c052b.webp)

1. 目前这个模型在实际测试中的表现一般，和 Phi-3 Mini 相比差距明显。当然，HF 很可能还在继续训练它。

   我们可以研究一下这个模型的训练数据集，以及全参数微调的方法。

   SmolLM 的训练用了三个高质量数据集：

   1. **Cosmopedia v2**：包含 28B token 的合成故事和代码，覆盖超过 4,000 个主题。

   2. **FineWeb-Edu**：高质量的教育内容数据集，去重后有 220B token。

   3. **Python-Edu**：包含 4B token 的 Python 代码。

      总共使用了 252B 训练 token，分布在整个 SmolLM 语料库中。


## 训练架构与超参数

SmolLM 的 135M 和 360M 版本用 600B token 训练，1.7B 版本用 1T token 训练。模型的层数很多，但 embedding 维度和隐藏层维度较小，整体结构又深又窄。所有模型都支持 2048 token 的上下文长度，使用的 tokenizer 词表有 49,152 个词条。

### 有监督全参数微调（SFT）

有监督微调（SFT）就是教模型如何回应人类的 prompt。SmolLM 用 HuggingFaceH4/ultrachat_200k 数据集做了微调。

### 蒸馏 DPO

直接偏好优化（Direct Preference Optimization，DPO）用来让模型对齐人类偏好。SmolLM 用 ultrafeedback_binarized 数据集做了蒸馏 DPO 训练。

## 微调代码

导入需要的包：

```
import torch, multiprocessing
from datasets import load_dataset
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    TrainingArguments
)
from trl import SFTTrainer, SFTConfig, DPOTrainer, DPOConfig
```

加载模型和数据集：

```
model_name = "HuggingFaceTB/SmolLM-135M"
#Tokenizer
tokenizer = AutoTokenizer.from_pretrained(model_name, use_fast=True)
tokenizer.pad_token = "<|im_end|>"
tokenizer.pad_token_id = 2
tokenizer.padding_side = 'left' #Necessary for FlashAttention compatibility
dataset_train_sft = load_dataset("HuggingFaceH4/ultrachat_200k", split="train_sft")
dataset_test_sft = load_dataset("HuggingFaceH4/ultrachat_200k", split="test_sft[:5%]")
```

加载要做 SFT 训练的模型，并开启 gradient checkpointing 来节省显存。

```
model = AutoModelForCausalLM.from_pretrained(
          model_name, attn_implementation=attn_implementation, device_map={"": 0}
)
model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':True})

# Define a chat template  
chat_template = """  
{%- for message in messages %}  
    {%- if message['role'] == 'user' %}  
        {{ '<|user|>' + message['content'] + '</s>' }}  
    {%- elif message['role'] == 'assistant' %}  
        {{ '<|assistant|>' + message['content'] + '</s>' }}  
    {%- elif message['role'] == 'system' %}  
        {{ '<|system|>' + message['content'] + '</s>' }}  
    {%- endif %}  
{%- endfor %}  
"""  
  
# Set the chat template  
tokenizer.chat_template = chat_template  
  
# Training configuration  
training_arguments = SFTConfig(  
    output_dir="./sft_smollm_135M/",  
    eval_strategy="steps",  
    do_eval=True,  
    optim="adamw_torch",  
    per_device_train_batch_size=32,  
    gradient_accumulation_steps=2,  
    per_device_eval_batch_size=32,  
    log_level="debug",  
    save_steps=500,  
    logging_steps=50,  
    learning_rate=2e-5,  
    fp16=not torch.cuda.is_bf16_supported(),  
    bf16=torch.cuda.is_bf16_supported(),  
    eval_steps=50,  
    max_steps=4000,  
    warmup_steps=30,  
    max_seq_length=2048,  
    lr_scheduler_type="linear",  
)  
```

开始训练

```
import os  
# Disable Weights & Biases  
os.environ["WANDB_DISABLED"] = "true"  
trainer = SFTTrainer(
        model=model,
        train_dataset=dataset_train_sft,
        eval_dataset=dataset_test_sft,
        tokenizer=tokenizer,
        args=training_arguments,
)

trainer.train()
```
训练期间的资源消耗：

![图片](https://github.com/davidsajare/david-share/blob/master/Deep-Learning/SmolLM-Full-Fine-Tuning/images/2.png)

训练结果：
![图片](https://github.com/davidsajare/david-share/blob/master/Deep-Learning/SmolLM-Full-Fine-Tuning/images/1.png)

## DPO 训练代码

加载模型：
```
model_name = "HuggingFaceTB/SmolLM-135M"
#Tokenizer
tokenizer = AutoTokenizer.from_pretrained(model_name, use_fast=True)
tokenizer.pad_token = "<|im_end|>"
tokenizer.pad_token_id = 2
tokenizer.padding_side = 'left' #Necessary for FlashAttention compatibility

model = AutoModelForCausalLM.from_pretrained(
          model_name, attn_implementation=attn_implementation, device_map={"": 0}
)
model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':True})
```
把上面 SFT 步骤训练出的 checkpoint 用作参考模型。
```
ref_model = AutoModelForCausalLM.from_pretrained(
          "./sft_smollm_135M/checkpoint-500", attn_implementation=attn_implementation, device_map={"": 0}
)
```
用默认的聊天模板格式化 UltraFeedback，用于 DPO 训练。
```
# 加载数据集  
dataset = load_dataset("HuggingFaceH4/ultrafeedback_binarized", split=["train_prefs", "test_prefs"])  
  
# 加载tokenizer并设置聊天模板  
tokenizer = AutoTokenizer.from_pretrained("HuggingFaceTB/SmolLM-135M")  
tokenizer.pad_token = tokenizer.eos_token   
# 定义聊天模板  
chat_template = """  
{%- for message in messages %}  
    {%- if message['role'] == 'user' %}  
        {{ '<|user|>' + message['content'] + '</s>' }}  
    {%- elif message['role'] == 'assistant' %}  
        {{ '<|assistant|>' + message['content'] + '</s>' }}  
    {%- elif message['role'] == 'system' %}  
        {{ '<|system|>' + message['content'] + '</s>' }}  
    {%- endif %}  
{%- endfor %}  
"""  
  
# 设置聊天模板  
tokenizer.chat_template = chat_template  
  
def process(row):  
    # 提取内容为字符串  
    def extract_content(data):  
        if isinstance(data, list):  
            return " ".join(item['content'] for item in data if isinstance(item, dict) and 'content' in item)  
        return data  
  
    chosen_content = extract_content(row["chosen"])  
    rejected_content = extract_content(row["rejected"])  
      
    # 使用聊天模板格式化消息  
    chat = [  
        {"role": "user", "content": chosen_content},  
        {"role": "assistant", "content": rejected_content}  
    ]  
    formatted_chat = tokenizer.apply_chat_template(chat, tokenize=False)  
    row["chosen"] = formatted_chat  
    row["rejected"] = formatted_chat  
    return row  
  
# 处理数据集  
dataset[0] = dataset[0].map(  
    process,  
    num_proc=multiprocessing.cpu_count(),  
    load_from_cache_file=False,  
)  
  
dataset[1] = dataset[1].map(  
    process,  
    num_proc=multiprocessing.cpu_count(),  
    load_from_cache_file=False,  
)  
  
print(dataset) 

```
结果如下：

![图片](https://github.com/davidsajare/david-share/blob/master/Deep-Learning/SmolLM-Full-Fine-Tuning/images/5.png)

设置 DPO 训练参数：
```
training_arguments = DPOConfig(
        output_dir="./dpo_smollm_135M/",
        evaluation_strategy="steps",
        do_eval=True,
        optim="adamw_torch",
        per_device_train_batch_size=32,
        gradient_accumulation_steps=2,
        per_device_eval_batch_size=32,
        log_level="debug",
        save_steps=500,
        fp16= not torch.cuda.is_bf16_supported(),
        bf16= torch.cuda.is_bf16_supported(),
        logging_steps=50,
        learning_rate=1e-7,
        eval_steps=50,
        max_steps=4000,
        warmup_steps=30,
        lr_scheduler_type="linear",
        beta=0.1,
)
trainer = DPOTrainer(
    model,
    ref_model=ref_model,
    args=training_arguments,
    train_dataset=dataset[0],
    eval_dataset=dataset[1],
    tokenizer=tokenizer,
)

trainer.train()
```
训练结果如下：

![图片](https://github.com/davidsajare/david-share/blob/master/Deep-Learning/SmolLM-Full-Fine-Tuning/images/6.png)

下面解释上图中的各项：
1. Step
   - **含义**：训练过程中的步数。
   - **作用**：表示训练当前进行到第几步。每一步通常对应一次参数更新。
2. Training Loss
   - **含义**：训练损失。
   - **作用**：衡量模型在训练数据上的表现。损失值越低，模型在训练数据上的表现越好。常见的损失函数有交叉熵损失等。
   - **负值说明**：在你的表格中，训练损失和验证损失都是正值（0.693100 和 0.693147），说明损失值是合理的。这个值接近二分类问题中随机猜测的损失值（log(2) ≈ 0.693），可能说明模型还没有明显学到有效的特征。
3. Validation Loss
   - **含义**：验证损失。
   - **作用**：衡量模型在验证数据上的表现。和训练损失一样，损失值越低，模型在验证数据上的表现越好。验证损失用来评估模型的泛化能力。
4. Rewards/chosen
   - **含义**：选中动作的奖励值。
   - **作用**：表示模型选择某个动作时得到的奖励。奖励值越高，说明选择这个动作越好。负值表示惩罚。
   - **负值说明**：负值表示惩罚。在你的表格中，选中动作和拒绝动作的奖励值都是负数（约 -5.77），说明模型无论选择还是拒绝动作都受到了惩罚。原因可能是模型的策略还没有优化好，导致奖励值偏低。
5. Rewards/rejected
   - **含义**：拒绝动作的奖励值。
   - **作用**：表示模型拒绝某个动作时得到的奖励。和选中动作的奖励值一样，负值表示惩罚。
6. Rewards/accuracies
   - **含义**：奖励的准确率。
   - **作用**：通常用来衡量模型中奖励信号的准确程度。值越高，模型在奖励信号上的表现越好。在这张表中，这一列的值都是 0，可能说明当前设置下没有计算这个指标。
7. Rewards/margins
   - **含义**：奖励的差值。
   - **作用**：表示选中动作和拒绝动作之间的奖励差。值越大，两者的奖励差别越大。在这张表中，这一列的值都是 0，可能说明当前设置下没有计算这个指标。
8. Logps/rejected
   - **含义**：拒绝动作的对数概率。
   - **作用**：表示模型拒绝某个动作的对数概率。对数概率用来计算损失函数、优化模型参数。值越低，拒绝这个动作的可能性越高。
   - **负值说明**：对数概率通常是负数，因为概率值在 0 到 1 之间，取对数后就是负值。在你的表格中，这些值在 -578 左右。这个值的绝对大小并不重要，重要的是它们的相对变化。如果训练中这些值逐渐减小（绝对值增大），可能说明模型在逐步学习。
9. Logps/chosen
   - **含义**：选中动作的对数概率。
   - **作用**：表示模型选择某个动作的对数概率。和拒绝动作的对数概率一样，值越低，选择这个动作的可能性越高。
10. Logits/rejected
    - **含义**：拒绝动作的 logits 值。
    - **作用**：Logits 是模型输出的未归一化概率分布。拒绝动作的 logits 值用来计算对数概率和损失函数。值越高，拒绝这个动作的可能性越高。
    - **负值说明**：Logits 值可正可负，取决于模型的输出。在你的表格中，这些值在 3.6 左右，而且比较稳定。Logits 值的绝对大小并不重要，重要的是选中动作和拒绝动作的 logits 值之差。
11. Logits/chosen
    - **含义**：选中动作的 logits 值。
    - **作用**：和拒绝动作的 logits 值一样，选中动作的 logits 值用来计算对数概率和损失函数。值越高，选择这个动作的可能性越高。

### 判断训练效果

- **损失值的变化**：如果训练损失和验证损失在训练过程中没有明显下降，可能说明模型没有有效地学到特征。可以尝试调整学习率、模型结构或数据预处理方法。
- **奖励值的变化**：如果选中动作和拒绝动作的奖励值在训练过程中没有明显变化，可能说明模型的策略没有优化好。可以尝试调整奖励函数或训练策略。
- **对数概率和 logits 值的变化**：这些值的绝对大小并不重要，重要的是它们在训练过程中的相对变化。如果训练中这些值逐渐减小（绝对值增大），可能说明模型在逐步学习。

### 改进建议

- **调整学习率**：尝试不同的学习率，看能否加快模型收敛。
- **增加训练数据**：更多的数据能帮助模型学到更好的特征。
- **调整模型结构**：尝试不同的模型结构，看能否提升模型性能。
- **检查数据预处理**：确保数据预处理步骤正确，避免数据质量问题影响训练效果。
