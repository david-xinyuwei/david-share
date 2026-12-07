# 用 Unsloth 微调 VLM

[![Area: Multimodal Models](https://img.shields.io/badge/Area-Multimodal%20Models-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

本文介绍微调 VLM 面临的挑战，以及如何用 Unsloth 微调 VLM，并给出微调代码和结果。

**注意：**

 Unsloth 免费版只支持单 GPU 运行。如果需要多 GPU 支持，要把 Unsloth 升级到 Pro 版或 Enterprise 版。


## 理解微调视觉语言模型的挑战

1. **模型参数规模**

   以 Qwen2-VL 7B 为例，它在基础模型 Qwen2 7B 上增加了一个图像编码器。虽然这增加了约 670 million 个参数（从 7.62 billion 增加到 8.29 billion），但和整个模型的规模相比，这并不是主要问题。

2. **图像 token 的序列长度**

   真正的挑战在于：图像编码器会把图像转换成大量图像 token，序列长度因此大幅增加，进而占用大量显存。例如，处理一张 200x300 像素的图像可能产生约 235 个图像 token，而更大的图像（如 2667x1786 像素）可能产生接近 2000 个图像 token。

   序列长度增加会大幅提高显存需求。所以微调 VLM 时，即使模型参数没有明显增加，也需要大量显存。

   

   ## 优化显存占用的方法

   ### 控制输入图像尺寸

   为了降低显存消耗，应该限制输入图像的最大尺寸。一般建议把图像最长边控制在 768 像素或 1024 像素以内。如果 GPU 显存为 12 GB，建议把最大尺寸设为 768 像素。

   下面是预处理图像的代码示例：

   这段代码把图像尺寸调整到可控范围，并把数据转换成对话格式，供后续处理使用。

   

   ### 用 Unsloth 优化微调过程

   Unsloth 是一个用来优化显存占用、加速微调过程的工具包。使用 Unsloth 可以节省大量显存。

   ### Unsloth 节省显存的本质

   Unsloth 节省显存的根本，在于优化模型微调过程中的显存使用，让大型视觉语言模型（VLM）在资源有限的硬件上也能完成微调。它主要通过以下方法实现：

1. **优化的梯度检查点**

   - **面向长序列的高效实现**：Unsloth 提供了专门优化的梯度检查点功能，特别适合处理长序列数据的模型，例如 VLM 中数量庞大的图像 token。
   - **降低显存消耗**：前向传播时有选择地保存中间激活值，反向传播时重新计算部分前向过程，从而减少需要存储的激活值数量，大幅降低显存占用。

2. **参数高效微调（PEFT）**

   - **使用 LoRA 技术**：Unsloth 集成了 LoRA（Low-Rank Adaptation）微调方法，在模型的特定权重矩阵上添加低秩适配器，而不是微调模型的全部参数。
   - **减少可训练参数数量**：LoRA 大幅减少了需要更新和存储的参数数量，降低了优化器状态和梯度的显存占用。

3. **灵活的模块化微调配置**

   - **选择性地微调模型组件**：Unsloth 允许用户根据任务需求，有选择地微调模型的不同部分，例如视觉编码器、语言模型层、注意力模块和 MLP 模块。
   - **减少不必要的计算和显存开销**：只微调必要的部分，避免微调整个模型带来的额外显存消耗。

4. **支持低精度训练和量化**

   - **4-bit 和 8-bit 量化**：Unsloth 支持以 4-bit 或 8-bit 精度加载模型（`load_in_4bit=True`），大幅降低模型权重的显存占用。
   - **以低精度存储优化器状态**：使用专门的优化器（如 `paged_adamw_8bit`），以 8-bit 精度存储优化器状态，进一步降低显存占用。

5. **高效的数据处理和预处理**

   - **控制输入数据规模**：在数据预处理阶段调整输入图像的尺寸，限制图像的最大边长，防止生成过长的图像 token 序列，避免超出显存上限。
   - **优化的 data collator**：Unsloth 为视觉数据提供了高效的 data collator，降低数据加载和处理过程中的内存开销。

6. **针对模型架构的优化**

   - **为 VLM 优化**：Unsloth 针对不同的 VLM 架构（如 Qwen2-VL、Llama 3.2 Vision、Pixtral）做了适配和优化，确保在这些模型上达到最佳显存效率。

     总之，Unsloth 通过以下核心策略节省显存：

- **优化计算过程**：减少需要存储的中间激活值和梯度数量。

- **降低数据精度和模型大小**：利用量化技术，降低模型权重和优化器状态的显存占用。

- **灵活选择要微调的模型组件**：只微调与任务相关的部分，减少不必要的计算和显存占用。

- **高效的数据预处理和处理**：控制输入数据的规模，优化数据加载过程。

  因此，Unsloth 的核心优势在于组合了多种优化手段，即使在显存有限的硬件环境中，也能有效地微调大型视觉语言模型。



## 训练代码

**用 Unsloth 加载模型**

```
from unsloth import FastVisionModel # FastLanguageModel for LLMs
import torch
from unsloth.trainer import UnslothVisionDataCollator
from trl import SFTTrainer, SFTConfig
from datasets import load_dataset

model, tokenizer = FastVisionModel.from_pretrained(
    "unsloth/Qwen2-VL-7B-Instruct",
    load_in_4bit = True, # Use 4bit to reduce memory use. False for 16bit LoRA.
    use_gradient_checkpointing = "unsloth", # True or "unsloth" for long context
```

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Multimodal-Models/Phi3-vision-Fine-tuning/Use-Unsloth-to-fine-tune-VLM/images/1.png)

设置要训练的模型

```
model = FastVisionModel.get_peft_model(
    model,
    finetune_vision_layers     = True, # False if not finetuning vision layers
    finetune_language_layers   = True, # False if not finetuning language layers
    finetune_attention_modules = True, # False if not finetuning attention layers
    finetune_mlp_modules       = True, # False if not finetuning MLP layers

    r = 16,           # The larger, the higher the accuracy, but might overfit
    lora_alpha = 16,  # Recommended alpha == r at least
    lora_dropout = 0,
    bias = "none",
    random_state = 3407,
)
```

训练数据集

```
dataset_train = load_dataset("HuggingFaceM4/DocumentVQA", split = "train[:1000]")
```

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Multimodal-Models/Phi3-vision-Fine-tuning/Use-Unsloth-to-fine-tune-VLM/images/2.png)

来看一个例子。

Prompt：

what is the date mentioned in this letter?

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Multimodal-Models/Phi3-vision-Fine-tuning/Use-Unsloth-to-fine-tune-VLM/images/3.jpg)

答案：

 [ "1/8/93" ]



**数据处理：**

```
max_size_img = 768


instruction = "You are an expert in document analysis. Answer the questions on the provided document.\n\n"
def convert_to_conversation(sample):
    width, height = sample["image"].size
    #resize the image
    if width >= max_size_img or height > max_size_img:
      if width > height:
          sample["image"] = sample["image"].resize((max_size_img, int(max_size_img*height/width)))
      else:
          sample["image"] = sample["image"].resize((int(max_size_img*width/height), max_size_img))

    conversation = [
        { "role": "user",
          "content" : [
            {"type" : "text",  "text"  : instruction+sample['question']},
            {"type" : "image", "image" : sample["image"]} ]
        },
        { "role" : "assistant",
          "content" : [
            {"type" : "text",  "text"  : sample["answers"][0]} ]
        },
    ]
    return { "messages" : conversation }
```

训练代码：

```
training_args = SFTConfig(
        per_device_train_batch_size = 8,
        gradient_accumulation_steps = 16,
        warmup_ratio = 0.1,
        max_steps = 200,
        # num_train_epochs = 1, # Uncomment this line to train on the full dataset
        learning_rate = 1e-4,
        bf16 = True,
        logging_steps = 25,
        save_steps = 100,
        save_total_limit = 2,
        optim = "paged_adamw_8bit",
        weight_decay = 0.01,
        lr_scheduler_type = "linear",
        seed = 3407,
        output_dir = "outputs/",
        report_to = "none",

        # Unsloth mentionned that we MUST put the below items for vision finetuning:
        remove_unused_columns = False,
        dataset_text_field = "",
        dataset_kwargs = {"skip_prepare_dataset": True},
        dataset_num_proc = 4,
        max_seq_length = 1024,
    )
```

```
FastVisionModel.for_training(model) # Enable for training!
trainer = SFTTrainer(
    model = model,
    tokenizer = tokenizer,
    data_collator = UnslothVisionDataCollator(model, tokenizer), # Must use!
    train_dataset = new_dataset_train,
    args = training_args
)
```

```
trainer_stats = trainer.train()
```

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Multimodal-Models/Phi3-vision-Fine-tuning/Use-Unsloth-to-fine-tune-VLM/images/4.png)

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Multimodal-Models/Phi3-vision-Fine-tuning/Use-Unsloth-to-fine-tune-VLM/images/5.png)

### 推理

```
model = Qwen2VLForConditionalGeneration.from_pretrained(
    "Qwen/Qwen2-VL-7B-Instruct", torch_dtype=torch.bfloat16, device_map="auto",attn_implementation="flash_attention_2"
)

adapter_path = "outputs/checkpoint-200/"
model = PeftModel.from_pretrained(model, adapter_path)
processor = AutoProcessor.from_pretrained("Qwen/Qwen2-VL-7B-Instruct")


dataset_test = load_dataset("HuggingFaceM4/DocumentVQA", split = "validation[:10]")

from PIL import Image

max_size_img = 768


instruction = "You are an expert in document analysis. Answer the questions on the provided document.\n\n"
def convert_to_conversation(sample):
    width, height = sample["image"].size
    #resize the image
    if width >= max_size_img or height > max_size_img:
      if width > height:
          sample["image"] = sample["image"].resize((max_size_img, int(max_size_img*height/width)))
      else:
          sample["image"] = sample["image"].resize((int(max_size_img*width/height), max_size_img))

    conversation = [
        { "role": "user",
          "content" : [
            {"type" : "text",  "text"  : instruction+sample['question']},
            {"type" : "image", "image" : sample["image"]} ]
        }
    ]
    return { "messages" : conversation }

processed_dataset = [convert_to_conversation(sample) for sample in dataset_test]
messages = processed_dataset[0]["messages"]

# Preparation for inference
text = processor.apply_chat_template(
    messages, tokenize=False, add_generation_prompt=True
)

image_inputs, video_inputs = process_vision_info(messages)
inputs = processor(
    text=[text],
    images=image_inputs,
    videos=video_inputs,
    padding=True,
    return_tensors="pt",
)
inputs = inputs.to("cuda")

# Inference: Generation of the output
generated_ids = model.generate(**inputs, max_new_tokens=128)
generated_ids_trimmed = [
    out_ids[len(in_ids) :] for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
]
output_text = processor.batch_decode(
    generated_ids_trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False
)
print(output_text)

```

```
dataset_test[0]["image"]																										
```

```
print(dataset_test[0]["question"])
print(dataset_test[0]["answers"])
```

What is name of university? 

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Multimodal-Models/Phi3-vision-Fine-tuning/Use-Unsloth-to-fine-tune-VLM/images/6.png)

['university of california', 'University of California', 'university of california, san diego']
