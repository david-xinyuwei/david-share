# 在 CPU 上高效使用 GGUF 格式的 LoRA 适配器：从入门到实践

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**


## 概述

Llama.cpp 推出了一个新功能：GGUF 现在支持加载 LoRA。我测了困惑度（perplexity）：把 torch 格式的合并模型（基座模型 + LoRA 适配器）转成 GGUF，困惑度只比“把基座模型和适配器分别转成 GGUF、再动态加载”低 3%。我采用了第二种方法：先把基座模型转成 GGUF，再量化到 4-bit，然后像视频里那样，动态加载 4bit 基座模型 + FP16 适配器。这是在 CPU 上的推理结果。希望对你有用。

***点击下面的图片，观看我在 YouTube 上的演示视频***：

[![GGUF-LoRA-demo1](https://raw.githubusercontent.com/xinyuwei-david/david-share/refs/heads/master/IMAGES/6.webp)](https://youtu.be/OBDo2nq5rak)




## 在 Azure 上运行

本项目的所有实验都在一台 **Azure GPU VM** 上完成。

| 项 | 详情 |
|---|---|
| **Azure VM** | [Standard_NC24ads_A100_v4](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-a100-v4-series) |
| **GPU** | NVIDIA A100 80GB PCIe |


## 几个要点

- GGUF 是最流行的格式，因为它对 CPU 友好。另外，GGUF 模型是单个文件，运行和部署都很方便。GGUF 支持大多数 transformer 架构。

- 转换成 GGUF 时，模型本身不应该是量化过的。

- GGUF 支持加载 LoRA。基座模型和适配器不必使用相同的数据类型。

- 转换 GGUF 时，可以选择转成 FP16 或某种量化格式。在后面的步骤中，我会把已转成 GGUF 的基座模型量化到 4 bit，适配器保持 FP16，然后动态加载并推理。

  - 量化前基座模型的推理速度：约 10.93 tokens/sec
  - 量化后基座模型的推理速度：34.26 tokens/sec



## 一、背景知识

### 1. 什么是 GGUF 格式？

**GGUF** 是一种二进制文件格式，用来存储量化后的大语言模型，设计目标是高效存储模型、加快加载。它把模型推理需要的所有内容（包括模型权重、tokenizer、配置文件等）打包进一个文件。这对在**资源受限的环境**（比如 CPU）中快速推理非常有帮助。

### 2. 什么是 LoRA？

**LoRA (Low-Rank Adaptation)** 是一种参数高效的微调方法。传统的微调需要更新并存储模型的全部参数，对大模型来说非常消耗资源。LoRA 引入**低秩矩阵**来更新模型权重，大幅减少需要训练和存储的参数量。这样一来，在普通硬件上也能微调大模型。

### 3. 为什么在 CPU 上使用 GGUF 格式的 LoRA 适配器？

把 LoRA 适配器转成 GGUF 格式，再和基座模型一起加载，有以下几个好处：

- **存储高效**：GGUF 格式经过优化，存储模型更紧凑。
- **加载快**：GGUF 格式的模型在推理时加载更快，启动时间更短。
- **节省资源**：不需要高端 GPU，在 CPU 上就能推理，降低硬件成本。
- **推理速度快**：GGUF 格式对推理做了优化，即使在 CPU 上也能达到比较快的速度。

------



## 二、GGUF 格式如何加速推理？

动手实践之前，先了解一下 GGUF 格式为什么能显著提升推理速度。

### 1. 高效的二进制格式

GGUF 使用优化过的二进制存储方式，能快速读取和解析模型权重。这减少了模型加载的开销，加快了推理的启动。

### 2. 一体化的模型文件

GGUF 格式把模型需要的所有组件（包括模型权重、tokenizer、配置文件等）打包进一个文件，避免了加载多个文件带来的 I/O 开销，进一步提升加载速度。

### 3. 支持模型量化

GGUF 格式支持多种量化精度（如 FP16、INT8、INT4 等）。通过量化，可以大幅缩小模型权重，降低内存占用和计算复杂度，从而加快推理。

### 4. 优化的内存访问

推理时，GGUF 格式的数据排布优化了内存访问模式，减少缓存未命中和内存带宽瓶颈，提高 CPU 的计算效率。

### 5. 专为 CPU 推理设计

GGUF 格式特别适合在 CPU 上运行模型，比如配合 `llama.cpp` 使用。它利用 CPU 的架构特性，避开了一些 GPU 专用的优化，因此在 CPU 上性能更好。

**实际效果：**

- 使用 GGUF 格式的模型，加载更快，推理延迟更低。
- 没有高性能 GPU 时，借助 GGUF 格式也能在普通电脑上运行大语言模型，响应速度可以接受。
- 很多开发者反馈，使用 GGUF 格式的量化模型（如 INT4 量化）时，在 CPU 上能做到接近实时的推理。

------



## 三、传统方法：合并 LoRA 适配器，再转成 GGUF 格式

实践中，使用 LoRA 适配器最初的流程通常是：

1. **训练 LoRA 适配器**：微调基座模型，得到 LoRA 适配器。
2. **合并适配器和基座模型**：用工具把 LoRA 适配器的权重合并进基座模型的权重。
3. **转换为 GGUF 格式**：把合并后的模型转成 GGUF 格式，用于推理。

### **问题**

这种方法的问题在于：

- **不灵活**：每来一个新的 LoRA 适配器，都要重新合并、重新转换，费时费力。
- **存储占用增加**：每个合并后的模型都是完整模型，占用大量磁盘空间。
- **操作复杂**：每个新任务都要重复类似的步骤，不利于快速迭代。

------



## 四、新方法：把基座模型和 LoRA 适配器分别转成 GGUF 格式

为了解决上面的问题，可以采用一种更灵活的方法：

1. **把基座模型转成 GGUF 格式**：将基座模型转换为 GGUF 格式。
2. **把 LoRA 适配器转成 GGUF 格式**：单独把 LoRA 适配器转换为 GGUF 格式。
3. **推理时一起加载**：推理时同时加载基座模型和 LoRA 适配器。

### **优势**

- **灵活**：推理时可以在不同的 LoRA 适配器之间自由切换，不用重新合并模型。
- **节省存储**：LoRA 适配器通常很小，占用的存储空间可以忽略不计。
- **操作简化**：省掉了合并模型这一步，降低了操作复杂度。
- **推理速度快**：借助 GGUF 格式的优势，即使在 CPU 上也能获得不错的推理速度。

### **详细操作步骤**

下面详细介绍如何在实践中实现上述流程。

#### **1. 把基座模型转成 GGUF 格式**

**步骤：**

- **下载基座模型**：从 Hugging Face 等平台获取预训练的基座模型。

- **使用转换脚本**：使用 `llama.cpp` 提供的 `convert_hf_to_gguf.py` 脚本。

  **示例代码：**

  下载 gguf 并在本地编译。

  ```
  git clone https://github.com/ggerganov/llama.cpp
  
  cd llama.cpp && GGML_CUDA=1 make && pip install -r requirements.txt
  ```

  **如果想完全在 CPU 上运行，可以把 `GGML_CUDA=1` 替换为：**

  ```
  make clean  
    
  LLAMA_CUDA=0 LLAMA_CUBLAS=0 make  
  ```

  **编译成功后，需要把 `llama-cli` 复制到 `/usr/lib/bin`。**

```
# Convert base model to GGUF format  
gguf_model = './SFT_LoRA_Merged/FP16.gguf'
python llama.cpp/convert_hf_to_gguf.py ./SFT_LoRA_Merged/ --outtype f16 --outfile {gguf_model}
```

- `--outtype f16`：把模型精度指定为 FP16。

#### **2. 把 LoRA 适配器转成 GGUF 格式**

**步骤：**

- **训练 LoRA 适配器**：用 PyTorch 等深度学习框架对基座模型做 LoRA 微调。

- **使用转换脚本**：使用 `llama.cpp` 提供的 `convert_lora_to_gguf.py` 脚本。

  **示例代码：**

```
python llama.cpp/convert_lora_to_gguf.py --outfile ./SFT_LoRA_Merged/f16_LoRA.gguf --outtype f16 ./Llama-3.2-3B-Instruct-UltraChat/
```

**注意：**

- 确保 LoRA 适配器和基座模型兼容，也就是基于同一架构和版本。

- 当前的转换脚本不支持包含 token embedding 和 language modeling head 的 LoRA 适配器。

#### **3. 推理时同时加载基座模型和 LoRA 适配器**

**步骤：**

- **用 `llama.cpp` 推理**：`llama.cpp` 支持同时加载基座模型和 LoRA 适配器。

  **示例代码：**

```
# Use the inference program of llama.cpp  
root@a100vm:~/llama.cpp# llama-cli -m ../Llama-3.2-3B-Instruct/ggml-model-q4_0.gguf --lora ../SFT_LoRA_Merged/f16_LoRA.gguf -p "You are a helpful assistant, your name is XinyuWei" --threads 24 --ctx-size 1024 --batch-size 512 --ubatch-size 16
```


**说明：**

- `-m` 指定基座模型的路径。
- `--lora` 指定 LoRA 适配器的路径。

- `--threads 24`

  - **设置**要使用的 CPU 线程数。
  - **影响** CPU 利用率和处理速度。
  - **适用于**想利用多核 CPU 加快生成速度的场景。

- `--ctx-size 1024`

  - **定义**上下文窗口的最大 token 数。
  - **影响**模型生成回复时能参考多少前文。
  - **适用于**需要模型在较长的输入或输出中保持上下文的场景。

- `--batch-size 512`

  - **指定**单个 batch 中处理的最大 token 数。
  - **影响**吞吐量和内存占用。
  - **适用于**想优化性能、在速度和资源消耗之间取得平衡的场景。

- `--ubatch-size 16`

  - **决定**逻辑 batch 内 micro-batch 的大小。

  - **影响**处理过程中的内存占用。

  - **适用于**内存资源有限、需要防止 out-of-memory 错误的场景。

    推理性能结果：

    ```
    Please respond with your text or question
    llama_perf_sampler_print:    sampling time =      62.18 ms /   749 runs   (    0.08 ms per token, 12045.67 tokens per second)
    llama_perf_context_print:        load time =     710.04 ms
    llama_perf_context_print: prompt eval time =      86.86 ms /    14 tokens (    6.20 ms per token,   161.18 tokens per second)
    llama_perf_context_print:        eval time =   25478.82 ms /   734 runs   (   34.71 ms per token,    28.81 tokens per second)
    llama_perf_context_print:       total time =   25818.11 ms /   748 tokens
    ```

------



## 五、两种方法的对比



### **1. 灵活性**

- **分别转换再加载**：可以随时切换 LoRA 适配器，适合需要频繁切换任务的场景。
- **合并后转换**：每次更换适配器都要重新合并，灵活性较差。

### **2. 存储空间**

- **分别转换再加载**：只需存储一个基座模型和多个小的 LoRA 适配器文件。
- **合并后转换**：每个合并后的模型都是完整模型，占用大量存储空间。

### **3. 困惑度**

- 根据实测，把 Torch 中合并好的模型转成 GGUF，困惑度只比“把基座模型和适配器分别转成 GGUF、再动态加载”低 3%。



### **4. 推理速度**

- 两种方法的推理速度和性能基本相同。GGUF 格式优化了推理速度，无论是否合并，模型加载到内存后的计算都很高效。

### **5. 适用场景**

- **分别转换再加载**：适合不包含 token embedding 和 language modeling head 的 LoRA 适配器，以及需要频繁更换适配器的场景。
- **合并后转换**：适合包含额外模块的 LoRA 适配器，或者面向特定任务的场景。

------



## 六、注意事项与建议



### **1. LoRA 适配器的限制**

当前的 `convert_lora_to_gguf.py` 脚本不支持包含 `embed_tokens` 和 `lm_head` 模块的 LoRA 适配器。如果你的适配器包含这些模块，建议用合并后转换的方法。

### **2. 关于 QLoRA 适配器**

如果你的 LoRA 适配器是用 QLoRA 方法微调的（也就是在量化后的基座模型上微调），直接把适配器转成 GGUF，再和量化配置不同的基座模型一起加载，可能导致性能下降。建议在和微调时相同的量化配置下操作。

### **3. 模型与适配器的兼容性**

确保基座模型和 LoRA 适配器基于同一个模型架构和版本。不兼容可能导致推理失败或结果不准确。

### **4. 量化与精度的选择**

- **基座模型**：可以选择合适的量化方案（如 `q4_0`、`q5_1` 等）来减少内存占用。
- **LoRA 适配器**：体积比较小，通常使用 FP16 精度，不再做进一步量化。

### **5. GGUF 的优势**

前面提到，GGUF 格式在推理速度上有明显优势。通过优化的存储方式和对量化的支持，GGUF 让大语言模型在 CPU 上也能快速、高效地推理，从而可以在资源受限的环境中运行复杂模型。

## 七、实践示例

**假设你有一个基座模型和多个 LoRA 适配器，希望在 CPU 上针对不同任务高效推理。**

**步骤：**

1. **把基座模型转成 GGUF 格式**，存放在固定位置。

2. **把所有 LoRA 适配器分别转成 GGUF 格式**。

3. **推理时**，根据任务加载对应的 LoRA 适配器，不用重新合并模型。

   **优势：**

- 只需保存一个基座模型，节省存储空间。
- 可以快速切换任务，提高开发和部署效率。
- 得益于 GGUF 格式的优化，即使在 CPU 上，推理速度也能满足需求。
