# AI 训练优化器选型

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

常见的优化器包括但不限于：  

- **SGD（随机梯度下降）：** 最基础的梯度优化方法。  
- **Momentum SGD：** 在 SGD 中加入动量，加快收敛。  
- **Adagrad：** 学习率自适应，按不同参数调整学习速度。  
- **Adam（自适应矩估计）：** 结合了动量和自适应学习率，应用广泛。  
- **AdamW：** Adam 的改进版，解决了权重衰减（weight decay）的问题。  
  

## 在 Azure 上运行

本项目的所有实验都在 **Azure GPU VM** 上完成。

| 项目 | 详情 |
|---|---|
| **Azure VM** | [Standard_NC24ads_A100_v4](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-a100-v4-series) |
| **GPU** | NVIDIA A100 80GB PCIe |


## AdamW 优化器的原理与显存消耗 

训练时，AdamW 会跟踪两个关键参数：  

- **一阶矩（动量，记作 \( m_t \)）：** 过去梯度的指数移动平均，引导优化朝正确的方向进行。动量累积了之前的梯度信息，让参数更新更平滑、更快。  
- **二阶矩（方差，记作 \( v_t \)）：** 梯度平方的指数移动平均，用来调整每个参数的学习率，防止在任何方向上更新过大。  
  

为每个模型参数额外存储这两个状态，会显著增加显存消耗。默认情况下，这些优化器状态使用 float32 数据类型，也就是说，优化器占用的显存是模型参数的两倍。  

例如：Llama 3.1 8B 模型有 8.03B 个参数，AdamW 优化器需要创建并存储：  
- **一阶矩：** 8.03B 个参数的动量。  
- **二阶矩：** 8.03B 个参数的二阶矩。  
  

总共需要额外存储 16.06B 个参数。每个参数占 4 字节（float32），因此优化器状态要消耗 16.06B × 4 = 64.24 GB 显存。  

## Paged AdamW 优化器  

Paged AdamW 是 AdamW 的一个变体，主要区别在于显存管理策略。它允许优化器状态在 GPU RAM 和 CPU RAM 之间切换，从而节省 GPU 显存。  

- **内存管理的分页机制：** GPU 显存不足时，优化器状态会“分页”到 CPU 内存。这和操作系统的内存分页类似，只在需要时才传输数据。  
- **优势：** 即使 GPU 显存有限，也能训练大模型。得益于 NVIDIA GPU 的统一内存技术，分页过程对性能的影响很小，能保证训练速度。  
  
## 代码中可以指定的优化器列表  

训练时可以指定以下优化器：  

['adamw_hf', 'adamw_torch', 'adamw_torch_fused', 'adamw_torch_xla', 'adamw_torch_npu_fused', 'adamw_apex_fused', 'adafactor', 'adamw_anyprecision', 'sgd', 'adagrad', 'adamw_bnb_8bit', 'adamw_8bit', 'lion_8bit', 'lion_32bit', 'paged_adamw_32bit', 'paged_adamw_8bit', 'paged_lion_32bit', 'paged_lion_8bit', 'rmsprop', 'rmsprop_bnb', 'rmsprop_bnb_8bit', 'rmsprop_bnb_32bit', 'galore_adamw', 'galore_adamw_8bit', 'galore_adafactor', 'galore_adamw_layerwise', 'galore_adamw_8bit_layerwise', 'galore_adafactor_layerwise', 'lomo', 'adalomo']



## 应对显存消耗的技术：量化与分页  

为了有效控制 AdamW 优化器的高显存消耗，可以采用以下两种技术：  

1. **8-bit 量化**  
  
   - **原理：** 把优化器状态从 float32（32 位精度）降到 int8（8 位精度），大幅减少显存占用。  
   - **效果：** Llama 3.1 模型的优化器状态所需显存从约 64 GB 降到 16 GB。量化可能引入一些数值误差，但对训练稳定性和 loss 的影响很小。  
  
2. **分页**  
  
   - **原理：** 利用 CUDA 的统一内存特性，在 GPU 显存不足时自动把优化器状态分页到 CPU 内存。  
   - **优势：**  
     - **高效：** 比手动卸载到 CPU 更高效，不需要显式管理数据传输。  
     - **灵活：** GPU 显存充足时，优化器状态完全留在 GPU 显存中，几乎没有性能开销。  

## 实验结果与分析  

我们在 A100 GPU 上测试了不同的优化器配置，结果如下：  

- **学习曲线对比（8-bit 量化 vs. 32-bit 精度）：** 优化器状态使用 8-bit 量化时，学习曲线与 32-bit 版本几乎没有差别。这说明 8-bit 量化能大幅节省显存，又不会对训练过程产生负面影响。  

- **显存消耗：**  
  - **标准 AdamW：** 受显存限制（超过 40 GB），无法在单块 GPU 上完整训练 Llama 3.1 模型。  
  - **Paged 优化器：** 只有使用 paged 优化器的配置才能避免显存溢出。借助分页技术，训练可以在 40 GB 的 GPU 上顺利完成。  
  
- **Paged 优化器的训练耗时：** paged 优化器对训练时间的影响不大。由于 8-bit 量化状态占用的显存更小，Paged AdamW 8-bit 甚至比 Paged AdamW 32-bit 跑得更快。  

  ![图片](images/wx-138ab5adb015.webp)

  ![图片](images/wx-9e315cbc2350.webp)
## 总结  

- **AdamW 优化器：** 训练大模型时表现好，但显存消耗高是主要瓶颈。  
- **8-bit 量化：** 降低优化器状态的精度，大幅减少显存占用，对训练效果的影响很小。  
- **分页技术：** 利用 GPU 的统一内存，在 GPU 和 CPU 之间自动分页优化器状态，有效解决显存受限的问题。  
- **实际意义：** 把 8-bit 量化和分页技术结合起来，就能用有限的硬件资源训练大模型，为模型训练的普及和推广提供了可行方案。 


## 测试代码
训练代码：
```
def fine_tune_llama(model_name, optim, bs, gs):
  #Tokenizer
  tokenizer = AutoTokenizer.from_pretrained(model_name, use_fast=True)
  tokenizer.pad_token = "<|finetune_right_pad_id|>"
  tokenizer.pad_token_id = 128004
  tokenizer.padding_side = 'right'

  ds = load_dataset("timdettmers/openassistant-guanaco")

  #Add the EOS token
  def process(row):
      row["text"] = row["text"]+tokenizer.eos_token
      return row

  ds = ds.map(
      process,
      num_proc= multiprocessing.cpu_count(),
      load_from_cache_file=False,
  )


  model = AutoModelForCausalLM.from_pretrained(
            model_name, device_map={"": 0}, attn_implementation=attn_implementation, torch_dtype=compute_dtype
  )

  model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':True})


  training_arguments = SFTConfig(
          output_dir="./Llama-3.1-8B_"+optim,
          optim=optim,
          per_device_train_batch_size=bs,
          gradient_accumulation_steps=gs,
          log_level="debug",
          save_strategy="no",
          logging_steps=25,
          learning_rate=1e-5,
          bf16 = True,
          num_train_epochs=1,
          warmup_ratio=0.1,
          lr_scheduler_type="linear",
          dataset_text_field="text",   
          report_to=[],
          max_seq_length=512,
  )

  trainer = SFTTrainer(
          model=model,
          train_dataset=ds['train'],
          tokenizer=tokenizer,
          args=training_arguments
 )
```

```
fine_tune_llama("meta-llama/Llama-3.1-8B", "adamw_torch", 1, 32)    
```

```
fine_tune_llama("meta-llama/Llama-3.1-8B", "paged_adamw_32bit", 1, 32)
```

```
fine_tune_llama("meta-llama/Llama-3.1-8B", "adamw_8bit", 1, 32)
```

```
fine_tune_llama("meta-llama/Llama-3.1-8B", "paged_adamw_8bit", 1, 32)
```



**参考**：*https://newsletter.kaitchup.com/p/fine-tuning-llms-with-32-bit-8-bit*
