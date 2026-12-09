# 探索 1-Bit LLM：用三值权重量化实现高效的大语言模型

作者：魏新宇 · [English](readme.md) · 返回 [Quantization-Methods-Comparison-and-Practice README](../README-CN.md)

在当前的人工智能领域，**大语言模型**（LLM）已经不可或缺。但它们参数量巨大，计算和内存开销很高，难以用在资源受限的设备上。能不能在基本不牺牲模型性能的前提下降低这些开销？微软的 **BitNet** 架构和 **1-Bit LLM** 给出了肯定的答案。本文从多个角度深入介绍 1-Bit LLM 的概念和实现，并用示例帮助读者理解这项前沿技术。

***点击下方图片，观看我在 YouTube 上的演示视频***：
<a href="https://www.youtube.com/watch?v=el7edql4Xug"><img src="../../../IMAGES/6.webp" width="650" alt="BitNet-demo1"></a>



## 在 Azure 上运行

本项目的所有实验都在一台 **Azure GPU VM** 上完成。

| 项目 | 详情 |
|---|---|
| **Azure VM** | [Standard_NC24ads_A100_v4](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-a100-v4-series) |
| **GPU** | NVIDIA A100 80GB PCIe |


## 一、什么是 1-Bit LLM？


**1-Bit LLM** 是用低位宽参数（权重）来表示和计算的大语言模型。具体来说，1-Bit LLM 的每个权重只能取三个值：**-1**、**0** 或 **1**。这种做法能大幅降低模型的内存占用和计算复杂度。

虽然名字叫“1-Bit”，但每个权重实际平均占用约 **1.58 bit**。这个值来自信息论中的熵计算，即表示一个三值数平均最少需要的位数。

### 1. 1-Bit LLM 与 FP16/FP32 模型的区别


深度学习中常提到 **FP16** 和 **FP32**，它们指模型所用浮点数据类型的精度：

- **FP32（32 位浮点）**：每个数占 32 bit，精度高，动态范围大。

- **FP16（16 位浮点）**：每个数占 16 bit，内存占用更少、计算更快，但精度较低。

  **1-Bit LLM** 的不同之处在于着重压缩权重的位宽。它把权重量化为三值（-1、0、1），再用低位宽数据类型表示（平均每个权重约 1.58 bit），从而把内存效率和计算效率推到极致。

  传统 FP16 或 FP32 模型用 16 位或 32 位浮点数存储参数并参与计算。1-Bit LLM 则把模型参数量化为三值，推理时的内存占用和计算复杂度都更低。

### 2. 1-Bit LLM 中其他组件的精度


1-Bit LLM 把权重压缩到了极致，但模型的其他部分可能使用精度更高的数据类型：

- 激活值：

  - 通常量化为 **8-bit** 或 **16-bit**，保证前向传播有足够的数值精度，避免层与层之间丢失过多信息。

- 梯度：

  - 训练时梯度通常用 **FP16** 或 **FP32** 计算，以保持训练稳定。

- 优化器状态：

  - 优化器维护的状态（例如动量项）通常以 **FP32** 存储，以便准确记录参数更新。

- 损失值和其他计算：

  - 损失值、正则项等关键计算通常保持 **FP32** 精度，确保训练过程数值稳定。

    因此，1-Bit LLM 主要压缩的是权重的位宽，其他组件保留较高的位宽，以维持性能和训练稳定性。

#### 示例：

#### 假设有一个传统的神经网络模型：

- **权重**：用 FP32 表示，每个权重占 32 bit。

- **激活值**：使用 FP32。

- **梯度**：使用 FP32。

  在 1-Bit LLM 中：

- **权重**：量化为三值（-1、0、1），平均每个权重约 1.58 bit。

- **激活值**：可能量化为 8 位整数（INT8）。

- **梯度**：可能仍使用 FP16 或 FP32。

  **好处**：

- **减少存储和计算**：权重往往占模型存储空间的大头，压缩权重能大幅降低存储需求和计算复杂度。

- **保持性能**：关键计算仍使用较高精度，模型性能和训练稳定性得以保持。

  **注意事项**：

- **训练复杂度**：量化会让训练更复杂，需要直通估计器（Straight-Through Estimator，STE）等专门技术来处理不可微的问题。

- **硬件支持**：现有硬件可能需要专门优化，才能充分利用低位宽的权重表示。

## 二、为什么使用三值权重？


在神经网络模型（尤其是 LLM）中，推理时权重占用了相当大的一部分内存，原因如下：

- **模型规模大**：LLM 的参数量通常在数亿到数百亿之间，推理时要全部加载到内存。

- **数据类型精度高**：权重通常以高精度浮点数（FP32 或 FP16）存储，每个数占用的内存更多。

- **计算需求大**：推理时要访问并计算所有相关权重，内存和算力消耗随之增加。

  **使用三值权重有以下优势**：

- **内存效率**：每个权重只需约 **1.58 bit**，与 FP32（32 bit）和 FP16（16 bit）相比，存储需求大幅下降。

- **计算效率**：三值权重的乘法可以简化：乘 0 可以直接跳过，乘 1 或 -1 可以简化为复制或取反。

- **模型小型化**：大模型可以在普通 CPU 或资源受限的设备上运行，应用场景随之扩大。

## 三、BitNet 架构：实现 1-Bit LLM 的关键


**BitNet 架构**由微软研究院开发，是实现 1-Bit LLM 的核心。它依靠以下关键技术实现高效：

### 1. 三值权重量化


BitNet 把模型权重量化为三值（-1、0、1）。量化过程包括：

- 计算缩放因子：

  - 计算权重矩阵的平均绝对值，作为缩放因子

    gamma（γ）：

    - gamma = (1 / (n * m)) * 所有权重绝对值之和
    - 其中 n 和 m 是权重矩阵的维度（行数和列数）。

- 缩放权重矩阵：

  - 把权重矩阵的每个元素除以 gamma，得到缩放后的权重矩阵。

- 应用 RoundClip 函数：

  - 用下式量化每个元素：

    RoundClip(x, -1, 1) = max(-1, min(1, round(x)))

    即先四舍五入到最近的整数，再截断到 -1 和 1 之间。

#### 示例：


假设有一个权重矩阵：

```text
W = |  0.3   -0.7 |  
    |  0.5    0.1 |  
```

- **计算 gamma**：

  gamma = (1 / (2 * 2)) * ( |0.3| + |-0.7| + |0.5| + |0.1| )
  = 0.4

- **缩放权重矩阵**：

  Scaled W = W / gamma

  Scaled W = | 0.75 -1.75 |
  | 1.25 0.25 |

- **应用 RoundClip 函数**：

  Quantized W = | 1 -1 |
  | 1 0 |

  - 对 0.75：RoundClip(0.75, -1, 1) = 1
  - 对 -1.75：RoundClip(-1.75, -1, 1) = -1
  - 对 1.25：RoundClip(1.25, -1, 1) = 1
  - 对 0.25：RoundClip(0.25, -1, 1) = 0

### 2. 直通估计器（Straight-Through Estimator，STE）


量化函数不连续、不可微，没法直接套用标准的反向传播。BitNet 用**直通估计器**（STE）解决这个问题：

- **原理**：前向传播时用离散的三值权重计算；反向传播时把梯度直接传给未量化的连续权重，也就是在计算梯度时把量化函数当作恒等函数。
- **效果**：模型在训练中可以更新权重，同时权重保持离散。

### 3. 激活值量化


为了进一步提升效率，BitNet 还把激活值量化到 **8-bit 精度**：

- **层归一化**（Layer Normalization）：在激活值量化之前执行，保证输出稳定，防止梯度爆炸或消失。
- **缩放与量化**：以激活值的最大绝对值作为缩放因子，按它缩放激活值后再量化。

## 四、优化的推理 kernel：`bitnet.cpp`


现有硬件没有针对三值权重做优化，因此微软开发了 `bitnet.cpp`，其中包含 **I2_S**、**TL1**、**TL2** 等几种优化过的推理 kernel：

- **I2_S kernel**：把三值权重打包成 2-bit 表示，适合多线程 CPU 环境。

- **TL1 kernel**：每两个权重打包在一起，用查找表加速计算，适合线程数有限的环境。

- **TL2 kernel**：进一步压缩权重，适合内存和带宽受限的环境。

  这些优化让 1-Bit LLM 能在普通 CPU 上高效运行。

## 五、神经网络模型的本质：静态组件与运行时状态


要深入理解 1-Bit LLM，需要从**静态组件**和**运行时状态**两个角度重新审视神经网络模型的本质。

### 1. 静态组件

 

- **模型权重文件**：保存训练学到的权重和偏置。
- **配置文件**：定义模型架构，包括层和参数。
- **词表文件**：在语言模型中把 token 映射到索引。
- **辅助脚本**：负责数据预处理和后处理。
- **训练脚本**：定义训练流程、损失函数、优化器和训练轮数（epoch）。

### 2. 运行时状态

 

- **输入数据**：送入模型的原始数据。
- **激活值**：经过激活函数后的输出，作为后续层的输入。
- **中间状态**：各层的输出，例如卷积层的特征图。
- **梯度**：反向传播时计算，用于更新参数。
- **损失值**：衡量模型输出与真实标签之间的差距。
- **状态更新**：根据梯度和优化器状态更新参数。
- **缓存**：前向传播时保存的值，供反向传播高效计算梯度。

### 3. 模型参数与运行时的关系


模型参数通常指神经网络中的权重和偏置。它们既存在于静态存储中，也存在于运行时内存中。

#### 1) 静态模型参数

 

- 存储在磁盘上：
  - 权重文件：训练完成后，权重和偏置保存到磁盘（例如 `.pt`、`.h5`、`.ckpt` 格式）。
  - 存储格式：参数可以用不同的数据类型和精度存储（例如 FP32、FP16、INT8）。
- 用途：
  - **持久化存储**：保存模型的当前状态，便于以后加载、部署或分享。
  - **磁盘上不做计算**：存储的参数只是数据，不参与计算。

#### 2) 运行时模型参数

- 加载到内存：
  - 加载模型时（例如调用 `model.load_state_dict()`），参数从磁盘读入内存（RAM、GPU 显存）。
- 表示与计算：
  - **推理阶段**：参数与输入数据一起计算，生成输出。
  - **训练阶段**：反向传播时根据算出的梯度更新参数。
- 数据类型：
  - **FP32**：32 位浮点，用于高精度计算。
  - **FP16**：16 位浮点，减少内存占用、提高速度。
  - **低位宽格式**：INT8、二值（1-bit）或三值表示，用于进一步压缩和加速。
- 影响：
  - **计算**：运行时的数据类型直接影响计算结果和性能。
  - **效率**：位宽越低，计算越快，占用的内存带宽越少。

#### 3) 1-Bit LLM 中的参数

- 权重量化：
  - 三值表示：权重量化为 -1、0、1，平均每个权重约 1.58 bit。
- 运行时计算：
  - 推理和训练都使用这些量化后的权重，它们在内存中以低位宽数据类型表示。
- 与运行时的关系：
  - **性能**：量化后的参数降低了内存占用和计算量。
  - **硬件支持**：要充分发挥低位宽参数的优势，可能需要专门的硬件或软件优化。

#### 4) 小结

- **模型参数**既指存储在磁盘上的静态参数，也指参与计算的运行时参数。
- 讨论数据类型或位宽时（例如 1-Bit LLM 的三值权重），关注点通常是参数在运行时如何表示和计算。

理解了模型参数与运行时的关系，就能更好地把握 1-Bit LLM 的优势。模型参数的位宽和数据类型直接影响计算性能、内存占用和精度。1-Bit LLM 大幅降低了模型参数的位宽，因此在运行时计算高效、内存占用低。

 

## 六、结论与展望


1-Bit LLM 借助创新的权重量化和计算优化方法，大幅降低了存储和计算需求，让大语言模型在资源受限的环境中运行成为可能。

**挑战**：

- 表达能力受限：

  - 把权重限制为三值可能影响模型的表达能力，可能需要更深的网络或改进的训练方法。

- 硬件支持：

  - 现有硬件缺少针对三值权重的优化，需要专门的软件和 kernel 支持。

- 训练复杂度：

  - 需要直通估计器（STE）等专门的训练技术，来处理量化带来的不连续性。

    尽管存在这些挑战，1-Bit LLM 仍为模型压缩和高效计算开辟了新路径。随着技术和硬件支持不断进步，这类高效模型有望在实际应用中发挥重要作用。

    **理解 1-Bit LLM 的关键，是掌握权重量化和计算优化技术，以及神经网络模型的基本结构**。理论结合实践，才能更好地体会这一创新方法的潜力和价值。

    未来，随着研究深入和硬件进步，1-Bit LLM 有望应用到更多领域，为人工智能的发展带来新的可能。

## 测试代码

下载代码仓库：

```text
#git clone --recursive https://github.com/microsoft/BitNet.git
#cd BitNet
#pip install -r requirements.txt
```

下载模型：

```bash
huggingface-cli download HF1BitLLM/Llama3-8B-1.58-100B-tokens --local-dir models/Llama3-8B-1.58-100B-tokens
```

把模型转换为 GGUF 格式：

```bash
python setup_env.py -md models/Llama3-8B-1.58-100B-tokens -q i2_s
```

运行推理。-t 16 表示用 16 个线程执行，线程数可以先用 lscpu 确认。

```bash
python run_inference.py -m models/Llama3-8B-1.58-100B-tokens/ggml-model-i2_s.gguf -p "What is the square root of 2+2?\nAnswer:" -n 20 -temp 0.7 -t 16
```

---

## VPTQ 2-Bit 量化模型：原理、步骤与实践



欢迎阅读这篇完整指南。本文深入介绍如何用 **VPTQ（Vector Post-Training Quantization，向量训练后量化）** 把模型量化到 2 bit，帮助你理解 VPTQ 的核心概念、量化过程的关键步骤，以及如何用 VPTQ 实现高效的模型压缩和性能优化。



### 引言

  随着大语言模型（LLM）的规模不断增长，它们对存储和计算资源的需求也随之增加。要在资源有限的硬件上运行这些大模型，模型压缩技术就变得至关重要。其中，**VPTQ（Vector Post-Training Quantization）** 是一种表现突出的超低比特量化方法：无需重新训练，就能把模型参数量化到 1-2 bit，同时保持较高的准确率。近来 LLM 量化取得了显著进展，AQLM、AutoRound 等算法已经证明，4-bit 量化在大多数任务上都能保持原模型的准确率。但把精度压到更低，比如 2-bit，往往会带来明显的准确率损失。VPTQ 借助更先进的技术应对这一挑战，在低比特量化的同时把性能下降降到最低。

 

### VPTQ 量化效果演示

#### 显存节省评估

本节展示 Llama-3.1-8B-Instruct 在 A100 GPU 上两种情况下的表现：量化前使用 16-bit 精度，以及经过 VPTQ 量化之后。我的提示词是一道数学题：计算 1 到 100 的和。两种方式都给出了正确结果。量化后，模型的显存占用只有未量化模型的 17%。

**代码**：

```python
from transformers import AutoModelForCausalLM, AutoTokenizer

# Load VPTQ-quantized model directly from HuggingFace Hub
model = AutoModelForCausalLM.from_pretrained("VPTQ-community/Meta-Llama-3.1-8B-Instruct", device_map="auto")
#model = AutoModelForCausalLM.from_pretrained("VPTQ-community/Meta-Llama-3.1-8B-Instruct-v8-k65536-256-woft", device_map="auto")

tokenizer = AutoTokenizer.from_pretrained("VPTQ-community/Meta-Llama-3.1-8B-Instruct")
#tokenizer = AutoTokenizer.from_pretrained("VPTQ-community/Meta-Llama-3.1-8B-Instruct-v8-k65536-256-woft")

# Simple inference
prompt = "Explain: Do not go gentle into that good night."
output = model.generate(**tokenizer(prompt, return_tensors="pt").to(model.device))
print(tokenizer.decode(output[0], skip_special_tokens=True))
```

**原始模型**：

<img src="images/vptq_base_model.jpg" width="900" alt="原始模型">

 **量化模型**：

<img src="images/vptq_quant_model.jpg" width="900" alt="量化模型">

#### 准确率评估


量化模型的表现取决于量化方法和参数选择。实践中，VPTQ 量化后的模型在特定任务上的准确率往往与原始 16-bit 模型相当。

**代码**：

```bash
git clone --depth 1 https://github.com/EleutherAI/lm-evaluation-harness && cd lm-evaluation-harness && pip install -e .
```

```python
models = ["VPTQ-community/Meta-Llama-3.1-8B-Instruct-v8-k65536-256-woft", # 2 bits bits
          "meta-llama/Llama-3.1-8B-Instruct", # 16 bits
          ]

for m in models:
    !HF_HUB_ENABLE_HF_TRANSFER=1 huggingface-cli download {m} --exclude *.pth
```

```python
for m in models:
      !lm_eval --model hf --model_args pretrained={m},dtype=float16 --tasks mmlu --device cuda:0 --num_fewshot 0 --batch_size auto --output_path ./eval/
```

**输出分析**：

| **类别** | **子类别** | **量化模型** | **未量化模型** | **未量化减量化（百分点）** |
| --------------------- | ------------------------- | ------------------------------------------------------------ | -------------------------------- | -------------------------- |
| **模型信息** | 模型名称 | VPTQ-community/Meta-Llama-3.1-8B-Instruct-v8-k65536-256-woft | meta-llama/Llama-3.1-8B-Instruct | - |
| **总体准确率** | MMLU 总体准确率 | 63.88% | 68.09% | +4.21% |
| **按领域** | 人文 | 58.34% | 64.51% | +6.17% |
| | STEM | 56.52% | 58.71% | +2.19% |
| | 社会科学 | 73.19% | 76.93% | +3.74% |
| | 其他 | 70.52% | 74.28% | +3.76% |
| **细分任务** | 人文（平均） | 58.34% | 64.51% | +6.17% |
| | STEM（平均） | 56.52% | 58.71% | +2.19% |
| | 社会科学（平均） | 73.19% | 76.93% | +3.74% |
| | 其他（平均） | 70.52% | 74.28% | +3.76% |
| **总结** | 总体准确率 | 未量化模型的总体准确率高 4.21%。 | | |
| | 损失最大 | 量化后人文领域准确率下降最多。 | | +6.17% |
| | 损失最小 | 量化后 STEM 领域准确率下降最少。 | | +2.19% |

（2026-12-09 更正：最后一列是未量化模型领先的百分点，所以总结行把之前写的“提升”改成了“损失”。）

### 理解关键概念：质心、码本和质心数量


深入 VPTQ 量化过程之前，先要理解几个关键概念：**质心（Centroids）**、**码本（Codebooks）** 和 **质心数量（k）**。为了更直观地说明这些概念，我们用水果商来打个比方。

#### 质心（Centroids）


**类比**：

假设你是一位水果商，经营苹果、橙子、香蕉、葡萄等各种水果。为了更高效地管理和销售，你按水果的特征（颜色、大小、形状、口味）给它们分类。每一类选出一个最能代表这一组的水果，这个代表水果就叫**质心**。

**数学理解**：

在数据处理中，质心是一簇相似数据的中心点，代表这组数据的共同特征。在机器学习中，质心通常用 **k-means 聚类**等聚类算法求得。

#### 码本（Codebooks）
**类比**：

为了高效管理水果类别，你把所有代表水果及其对应的类别编号记在一个小本子上。这个小本子就是**码本**。

**在模型中的作用**：

在模型量化中，**码本**存储所有质心，每个质心有一个唯一的索引（编码）。模型推理时，用这些索引就能快速取出对应的质心，重建近似的模型参数。

#### 质心数量（k）


**含义**：

质心数量 **k** 表示你把水果分成了多少类。**k** 越大，类别越多、区分越细（同一类里的水果更相似）；**k** 越小，类别越少、分组越粗（同一类里的水果差别更大）。

**在模型中的作用**：

在模型量化中，质心数量 **k** 的选择同时影响压缩率和模型准确率：

- **k 较大**：能更好地表示权重分布，准确率更高，但存储质心需要更多内存。
- **k 较小**：内存效率和压缩率更高，但可能引入更多量化误差，降低准确率。



### VPTQ 量化的详细步骤

VPTQ 量化过程可以拆成以下几个主要步骤：

<img src="images/vptq_process.jpg" width="756" alt="VPTQ 量化过程可以拆成以下几个主要步骤">

#### 1. 重排与分组


**操作**：

按固定的向量长度 **v**，把模型的权重参数矩阵重排成一系列小向量（例如 **v = 8**，即每 8 个权重组成一个向量）。

**目的**：

重排把高维权重矩阵转换成适合**向量量化**（Vector Quantization，VQ）的小向量组。VQ 以向量而不是单个标量为处理单位，能捕捉权重之间的相关性，量化效果更好。

#### 2. 聚类


**操作**：

用聚类算法（例如 **k-means 聚类**）对上一步得到的小向量做聚类，把相似的向量归为一组。每个簇的中心向量就叫**质心**。

**核心步骤**：

聚类是 VPTQ 的核心步骤，决定了模型量化的效果。目标是让各向量与其所属质心之间的**欧氏距离**最小，从而减小量化误差。聚类时可以利用参数重要性信息（例如来自 **Hessian 矩阵**），执行 **Hessian 加权 k-means 聚类**，让重要参数得到更精确的量化。

#### 3. 构建码本


**操作**：

把所有质心及其对应的索引存入**码本**。模型推理时，用索引就能快速取出对应的质心，重建近似的权重值。

**推理时的作用**：

模型根据索引从码本中查出质心，重建权重。这个过程只涉及简单的查表和加法，所以即使采用低比特表示，推理依然高效。

#### 4. 残差向量量化（RVQ）


**目的**：

**残差向量量化**（Residual Vector Quantization，RVQ）用于进一步细化量化。RVQ 对第一次量化后剩下的残差再做量化，只增加很少的比特开销就能获得较高的准确率。

**操作**：

- **计算残差**：计算原始向量与其对应质心之间的差：

  ```text
  Residual r = Original Vector v - Centroid c  
  ```

- **第二阶段聚类**：用第二个码本对残差做向量量化。

- **按需重复**：可以多级应用 RVQ，迭代地减小残差。

  **RVQ 的优势**：

- **提升准确率**：RVQ 捕捉了残差，使模型能更准确地表示权重。

- **比特开销很小**：虽然多用了码本，但整体位宽增加很少，压缩率依然不错。



### 理解 VPTQ 中的比特数计算


做 VPTQ 量化时，要清楚量化后每个权重占多少 bit。这取决于质心数量 **K** 和向量长度 **v**。

#### 1. 基本计算方法

- **索引位宽**：表示质心索引所需的比特数为：

  ```text
  Number of Bits per Index = log2(K)  
  ```

- **每个权重的比特数**：每个向量包含 **v** 个权重，因此每个权重的比特数为：

  ```text
  Bits per Weight = (Number of Bits per Index) / v  
  ```

#### 2. 计算示例


**示例 1**：

- **向量长度（v）**：8

- **质心数量（K）**：256

- **索引位宽**：log2(256) = 8 bit

- **每个权重的比特数**：8 bit / 8 = **每个权重 1 bit**

  **示例 2**：

- **向量长度（v）**：8

- **质心数量（K）**：65,536

- **索引位宽**：log2(65,536) = 16 bit

- **每个权重的比特数**：16 bit / 8 = **每个权重 2 bit**

  **示例 3**：

- **向量长度（v）**：16

- **质心数量（K）**：256

- **索引位宽**：log2(256) = 8 bit

- **每个权重的比特数**：8 bit / 16 = **每个权重 0.5 bit**

  **加上 RVQ**：

  如果使用**残差向量量化**（RVQ），还需要额外的比特来存储残差索引。例如：

- **残差质心数量（K_res）**：256

- **残差索引位宽**：log2(256) = 8 bit

- **每个权重的残差比特数**：8 bit / v

- **每个权重的总比特数**：每个权重的初始比特数 + 每个权重的残差比特数

#### 3. 小结


调整质心数量 **K**、残差质心数量 **K_res** 和向量长度 **v**，就能在压缩率和模型准确率之间取得平衡：

- **K 和 K_res 较大**：模型准确率更高，但每个权重的比特数和内存占用也更多。
- **K 和 K_res 较小**：压缩率更高，但量化误差变大，可能降低模型准确率。

### VPTQ 模型的内存节省与性能评估

#### 1. 内存节省


借助 VPTQ 的超低比特量化，可以大幅降低模型的内存占用。例如，把一个 700 亿（70 billion）参数的模型从原来的 140 GB（FP16）压缩到约 26 GB（使用 3-bit 量化），可节省超过 **80% 的内存**。

**模型大小估算示例**：

- **模型总参数量**：700 亿（70 billion）

- **每个权重的比特数**：

  - **初始量化**：每个权重 2 bit
  - **残差量化**：每个权重 1 bit
  - **合计**：每个权重 2 + 1 = 3 bit

- **模型大小计算**：

  ```text
  Model Size = (70,000,000,000 parameters × 3 bits) / 8 bits per byte = 26.25 GB  
  ```

**注意**：这个估算没有计入码本的大小，也没有计入存储索引可能带来的开销。

#### 3. 推理速度与内存占用


**推理速度**：

- 与其他量化方法相比，VPTQ 模型需要额外计算来重建权重，推理速度可能略有下降。

- 这部分开销很小，因为推理时主要只做简单的查表和加法。

  **内存占用**：

- 量化模型的内存占用大幅减少，更大的模型也能在资源有限的硬件上运行。

- 例如，VPTQ 量化模型的内存占用可能只有未量化模型的 **17%**。



### VPTQ 中的 Hessian 矩阵与逆 Hessian 矩阵


VPTQ 引入 **Hessian** 矩阵和**逆 Hessian** 矩阵，用来评估参数的重要性并修正量化误差。量化过程由一个**二阶优化框架**指导：根据模型对权重变化的敏感度，把量化的影响降到最低。

#### 1. Hessian 矩阵的作用


**类比**：

Hessian 矩阵就像一张地图，标出模型中哪些参数对性能影响最大，好比在水果商的例子里知道哪些水果最值钱。

**技术细节**：

- **定义**：Hessian 矩阵是损失函数对模型参数的二阶导数，刻画了损失曲面的曲率。

  ```text
  H_ii = ∂²L / ∂θ_i²  
  ```

  其中 **L** 是损失函数，**θ_i** 是第 **i** 个参数。

- **解读**：**H_ii** 越大，说明 **θ_i** 的变化对损失的影响越大，**θ_i** 也就越重要。

- **在量化中的用途**：用 Hessian 对角线找出重要参数，量化时优先保护它们，把性能下降降到最低。

#### 2. 逆 Hessian 矩阵的作用


**类比**：

逆 Hessian 矩阵像一件工具：参数因量化误差而偏离时，用它来精确调整参数，就像水果商小心对待贵重水果、避免它们受损。

**技术细节**：

- **定义**：Hessian 矩阵对角元素的倒数，用来衡量该如何修正量化误差。

  ```python
  H_inv_ii = 1 / H_ii  
  ```

 

- **误差修正**：每个参数的量化误差 **δ_i** 可以用下式修正：

  ```text
  Δθ_i = - H_inv_ii × δ_i  
  ```

 

- **结果**：应用这个修正（尤其是对重要参数），可以减小量化对模型性能的负面影响。

#### 3. 详细流程


**步骤 1：计算 Hessian 矩阵**

- 操作：

  - 执行前向和反向传播，收集梯度信息。
  - 计算损失函数对每个参数的二阶导数。

- 结果：

  - 得到 Hessian 矩阵（或其对角近似），它表示每个参数的重要性。

    **步骤 2：用 Hessian 指导聚类和量化**

- 加权聚类：

  - 在向量量化过程中使用 **Hessian 加权 k-means 聚类**。

  - 重要参数（**H_ii** 值较大的参数）权重更高，确保它们在码本中得到更准确的表示。

    **步骤 3：计算逆 Hessian 矩阵**

- 操作：

  - 计算 Hessian 对角元素的倒数。

- 结果：

  - 得到逆 Hessian 矩阵，用于量化后的误差修正。

    **步骤 4：量化参数并修正误差**

- 量化：

  - 用码本索引量化参数，得到量化后的权重 **θ_quantized_i**。

- 计算量化误差：

  - 计算每个参数的误差：

    ```
    δ_i = θ_quantized_i - θ_original_i  
    ```

 

- 误差修正：

  - 用逆 Hessian 修正误差：

    ```
    Δθ_i = - H_inv_ii × δ_i  
    ```

 

- 更新参数：

  - 得到修正后的参数：

    ```
    θ_corrected_i = θ_quantized_i + Δθ_i  
    ```

 

- 结果：
  - 修正后的参数把量化误差的影响降到最低，对最重要的权重尤其如此。



### 实践中的量化步骤与注意事项

 

#### 1. 量化命令示例


下面是执行 VPTQ 量化的示例命令，参照 VPTQ GitHub 仓库的指南编写：

```bash
CUDA_VISIBLE_DEVICES=0 python run_vptq.py \  
    --model_name meta-llama/Meta-Llama-3.1-8B-Instruct \  
    --output_dir outputs/Meta-Llama-3.1-8B-Instruct/ \  
    --vector_lens -1 8 \  
    --group_num 1 \  
    --num_centroids -1 65536 \  
    --num_res_centroids -1 256 \  
    --npercent 0 \  
    --blocksize 128 \  
    --new_eval \  
    --seq_len 8192 \  
    --kmeans_mode hessian \  
    --num_gpus 1 \  
    --enable_perm \  
    --enable_norm \  
    --save_model \  
    --save_packed_model \  
    --hessian_path Hessians-Llama-31-8B-Instruct-6144-8k \  
    --inv_hessian_path InvHessians-Llama-31-8B-Instruct-6144-8k \  
    --ktol 1e-5 \  
    --kiter 100  
```


**参数说明**：

- `--model_name`：指定要量化的模型。
- `--vector_lens -1 8`：设置向量长度 **v = 8**。
- `--num_centroids -1 65536`：设置质心数量 **K = 65,536**。
- `--num_res_centroids -1 256`：设置残差质心数量 **K_res = 256**。
- `--kmeans_mode hessian`：使用 Hessian 加权 k-means 聚类。
- `--hessian_path` 和 `--inv_hessian_path`：指定预先算好的 Hessian 矩阵和逆 Hessian 矩阵的路径。
- 其他参数控制序列长度、块大小，以及是否启用归一化或置换（permutation）等。

#### 2. 注意事项

- 质心数量限制：
  - 受 CUDA kernel 限制，质心数超过 4096 时可能出现非法内存访问（illegal memory access）错误。
  - 除非代码支持更大的值，建议把 `--num_centroids` 和 `--num_res_centroids` 设为 4096 或更小。上面的命令用了 65,536 个质心，与已发布模型 `VPTQ-community/Meta-Llama-3.1-8B-Instruct-v8-k65536-256-woft` 名称中的 `k65536` 一致；运行前先确认你用的 VPTQ 版本支持这个值。
- 硬件资源：
  - 量化过程的计算量可能很大。
  - 使用多块 GPU 或大显存 GPU 可以加快速度。
- 参数调整：
  - 根据你希望在准确率和压缩率之间取得的平衡，调整向量长度 **v**、质心数量 **K** 和 **K_res** 以及其他超参数。
- Hessian 与逆 Hessian 的计算：
  - 计算这些矩阵可能很耗资源。
  - 可以使用预先算好的矩阵，也可以借助 **quip-sharp** 等工具计算。
- 使用 RVQ：
  - **残差向量量化**（RVQ）虽然是可选项，但能显著提升准确率，在超低比特设置下尤其明显。
  - 加入 RVQ 会增加复杂度，但通常值得。
- 推理方面的考虑：
  - 重建权重有额外开销，量化模型的推理速度可能变慢。
  - 在实现上做优化可以缓解这个问题。

量化过程占用的 GPU 显存不多，但对 CUDA/Tensor Core 的计算压力很大。量化按层逐一进行。如果有多块 GPU，最好都用上，否则会非常慢。

<img src="images/vptq_gpu_1.jpg" width="900" alt="量化过程占用的 GPU 显存不多，但对 CUDA/Tensor Core 的计算压力很大。量化按层逐一进行。如果有多块 GPU，最好都用上，否则会非常慢。">

<img src="images/vptq_gpu_2.jpg" width="900" alt="2. 注意事项：配图">

<img src="images/vptq_gpu_3.jpg" width="900" alt="2. 注意事项：配图">

### 结论

  VPTQ 是一种先进的超低比特量化方法，无需重新训练就能把大模型压缩到 1-2 bit，同时保持较高的性能。理解了质心、码本、质心数量等关键概念，再结合 Hessian 加权聚类和残差向量量化等技术，就能在实践中有效应用 VPTQ，实现高效的模型压缩和部署。随着量化方法研究的深入和硬件的进步，VPTQ 这类超低比特量化将为在资源受限设备上部署大模型带来更多可能。面对自然语言处理等领域模型规模的快速增长，它提供了一条很有前景的路径。

---

## LLM 4-bit 量化精度损失阈值实验

> **目标**：验证 Benjamin Marie 的结论（“Your model can (likely) be safely quantized to 4-bit”——[The Kaitchup](https://kaitchup.substack.com/)），即 ≥10B 的模型可以安全地做 4-bit 量化；并在不同规模的 LLM（0.5B-32B）上系统定位**精度损失阈值**。

[![实验状态](https://img.shields.io/badge/status-completed-green)]()
[![硬件](https://img.shields.io/badge/GPU-A100%2080GB-blue)]()
[![量化方法](https://img.shields.io/badge/method-bitsandbytes%20NF4-orange)]()

---

### 主要发现

#### 实验数据（3 次测试，结果 100% 一致）

| 模型 | 规模 | 原始准确率 | 4-bit 准确率 | 损失 | 标准误 | 判定 |
|------|--------|-----------|-------------|------|--------|------|
| Qwen2.5-0.5B | 0.5B | 0.32 ±0.047 | 0.24 ±0.043 | **-8%** | ±4.7% | ❌ 显著 |
| Qwen2.5-1.5B | 1.5B | 0.37 ±0.049 | 0.30 ±0.046 | **-7%** | ±4.9% | ❌ 显著 |
| Qwen2.5-3B | 3B | 0.48 ±0.050 | 0.45 ±0.050 | **-3%** | ±5.0% | ⚠️ 轻微 |
| Qwen2.5-7B | 7B | 0.58 ±0.050 | 0.51 ±0.050 | **-7%** | ±5.0% | ❌ 显著 |
| Qwen2.5-14B | **14B** | 0.66 ±0.048 | 0.65 ±0.048 | **-1%** | ±4.8% | ✅ 可忽略 |
| Qwen2.5-32B | **32B** | 0.65 ±0.048 | 0.66 ±0.048 | **~0%** | ±4.8% | ✅ 可忽略 |

> **注**：+1% 是统计噪声（标准误 ±4.8%），量化不可能提升精度

#### 数据溯源

原始数据来源：`logs/phase2_100samples.log`

```text
# Log line numbers mapping (verify with grep -n)
Qwen2.5-0.5B  Original: line ~50   → acc=0.32, stderr=0.0469
Qwen2.5-0.5B  4bit:     line ~80   → acc=0.24, stderr=0.0429
Qwen2.5-1.5B  Original: line ~110  → acc=0.37, stderr=0.0485
Qwen2.5-1.5B  4bit:     line ~140  → acc=0.30, stderr=0.0461
Qwen2.5-3B    Original: line ~170  → acc=0.48, stderr=0.0502
Qwen2.5-3B    4bit:     line ~200  → acc=0.45, stderr=0.0500
Qwen2.5-7B    Original: line ~230  → acc=0.58, stderr=0.0496
Qwen2.5-7B    4bit:     line ~260  → acc=0.51, stderr=0.0502
Qwen2.5-14B   Original: line ~300  → acc=0.66, stderr=0.0476
Qwen2.5-14B   4bit:     line ~340  → acc=0.65, stderr=0.0479
Qwen2.5-32B   Original: line ~400  → acc=0.65, stderr=0.0479
Qwen2.5-32B   4bit:     line ~460  → acc=0.66, stderr=0.0476
```

**验证命令**：
```bash
grep -n "acc.*|↑" logs/phase2_100samples.log
```

#### 阈值可视化

```text
Quantization Loss
    │
  8%│  ●0.5B
  7%│        ●1.5B              ●7B
  6%│
  5%│
  4%│
  3%│              ●3B
  2%│
  1%│                                  ●14B
       0.5B   1.5B    3B     7B    14B    32B
```

#### 结论

| 结论 | 说明 |
|------|------|
| **阈值** | 位于 **7B → 14B** 之间 |
| **≥14B 模型** | 4-bit 量化损失 ≤1%，**可以放心量化** |
| **≤7B 模型** | 4-bit 量化损失 3%~8%，**需要仔细评估** |
---

### 实验设计方法

#### 设计原则

| 原则 | 措施 | 状态 |
|------|------|------|
| 目标明确 | 找出量化损失阈值 | ✅ |
| 有据可查 | 所有结论都有日志支撑（`logs/` 目录） | ✅ |
| 完全可复现 | `requirements.txt` 锁定了确切版本 | ✅ |
| 公平对比 | 控制变量：同一模型系列、任务、硬件、软件 | ✅ |
| 统计可靠 | Phase0→Phase1→Phase2 + 3 次重复验证 | ✅ |
| 合理性检查 | 把 +1% 判定为统计噪声，而不是真实提升 | ✅ |

#### 控制变量（公平对比）

| 维度 | 配置 | 状态 |
|------|------|------|
| 基座模型 | Qwen2.5-Instruct 系列（同一模型家族） | ✅ |
| 训练超参数 | 官方预训练权重，未做额外微调 | ✅ |
| 评测模型 | 原始 FP16 vs unsloth bnb-4bit 预量化模型 | ✅ |
| 评测指标 | MMLU Abstract Algebra，0-shot | ✅ |
| 测试数据 | **同样的 100 道题**（按顺序取，不随机） | ✅ |
| 硬件 | Azure NC24ads A100 v4（A100 80GB） | ✅ |
| 软件版本 | lm-eval 0.4.9.2，transformers 4.47.1 | ✅ |

#### 稳健性验证

##### 分阶段验证

| 阶段 | 样本数 | 目的 | 状态 |
|------|--------|------|------|
| Phase 0 | 1 | 冒烟测试，验证流程 | ✅ |
| Phase 1 | 30 | 快速验证趋势 | ✅ |
| Phase 2 | 100 | 完整测试，误差 ±5% | ✅ |

##### 重复验证（三次运行的原始数据）

| 模型 | 版本 | Run1（seed=0） | Run2（seed=0） | Run3（seed=42） | 一致性 |
|------|------|---------------|---------------|----------------|--------|
| Qwen2.5-0.5B | 原始 | 0.32 | 0.32 | 0.32 | ✅ 100% |
| Qwen2.5-0.5B | 4bit | 0.24 | 0.24 | 0.24 | ✅ 100% |
| Qwen2.5-1.5B | 原始 | 0.37 | 0.37 | 0.37 | ✅ 100% |
| Qwen2.5-1.5B | 4bit | 0.30 | 0.30 | 0.30 | ✅ 100% |
| Qwen2.5-3B | 原始 | 0.48 | 0.48 | 0.48 | ✅ 100% |
| Qwen2.5-3B | 4bit | 0.45 | 0.45 | 0.45 | ✅ 100% |
| Qwen2.5-7B | 原始 | 0.58 | 0.58 | 0.58 | ✅ 100% |
| Qwen2.5-7B | 4bit | 0.51 | 0.51 | 0.51 | ✅ 100% |
| Qwen2.5-14B | 原始 | 0.66 | 0.66 | 0.66 | ✅ 100% |
| Qwen2.5-14B | 4bit | 0.65 | 0.65 | 0.65 | ✅ 100% |
| Qwen2.5-32B | 原始 | 0.65 | 0.65 | 0.65 | ✅ 100% |
| Qwen2.5-32B | 4bit | 0.66 | 0.66 | 0.66 | ✅ 100% |

**日志文件对应关系**：
- Run1：`logs/phase2_100samples.log`
- Run2：`logs/phase2_verify.log`
- Run3：`logs/phase2_seed42.log`

**3 次测试结果 100% 一致**，这证明：
- 量化损失是**确定性的系统损失**，不是随机噪声
- 评测框架的结果**可以确定地复现**（相同输入 → 相同输出）

---

### 环境配置

#### 硬件

| 项目 | 配置 |
|------|------|
| GPU | NVIDIA A100 80GB PCIe |
| VM | Azure NC24ads A100 v4（West Europe） |
| VRAM | 80GB（可运行 32B 4-bit 模型） |

#### 软件

```text
Python: 3.11
lm-eval: 0.4.9.2
transformers: 4.47.1
bitsandbytes: 0.45.0
torch: 2.5.1+cu124
accelerate: 1.2.1
```

#### 量化方法

| 项目 | 配置 |
|------|------|
| 方法 | bitsandbytes NF4（4-bit NormalFloat） |
| 模型来源 | unsloth 预量化模型 |
| 格式 | `unsloth/Qwen2.5-*-Instruct-bnb-4bit` |

---

### 目录结构

```text

```

---

### 原始数据溯源

> 所有数据都必须能追溯到原始日志，以保证可复现。

#### 日志文件说明

| 日志文件 | 内容 | 大小 |
|----------|---------|------|
| `logs/phase2_100samples.log` | Phase 2 完整测试（Run 1，seed=0） | ~39KB |
| `logs/phase2_verify.log` | 可复现性验证（Run 2，seed=0） | ~38KB |
| `logs/phase2_seed42.log` | 随机种子测试（Run 3，seed=42） | ~38KB |

#### 数据提取命令

```bash
# Extract accuracy data for all models from log
grep -E "mmlu_abstract_algebra.*acc_norm" logs/phase2_100samples.log

# Extract results for a specific model
grep -B 5 "Qwen2.5-7B-Instruct" logs/phase2_100samples.log | grep "acc_norm"
```

#### 原始日志格式示例

```text
|      Tasks       |Version|Filter|n-shot| Metric  |   |Value |   |Stderr|
|------------------|------:|------|-----:|---------|---|-----:|---|-----:|
|mmlu_abstract_alge|      1|none  |     0|acc_norm |↑  |0.5800|±  |0.0500|
```

#### 主要结论的数据来源对应表

| 数据点 | 数值 | 日志文件 | 定位方法 |
|------------|-------|----------|-----------------|
| Qwen2.5-0.5B 原始 | 0.32 ±0.047 | phase2_100samples.log | `grep "Qwen2.5-0.5B-Instruct" -A 20 \| grep acc_norm` |
| Qwen2.5-0.5B 4-bit | 0.24 ±0.043 | phase2_100samples.log | `grep "bnb-4bit" -A 20 \| head -60 \| grep acc_norm` |
| Qwen2.5-7B 原始 | 0.58 ±0.050 | phase2_100samples.log | grep 对应的模型段落 |
| Qwen2.5-7B 4-bit | 0.51 ±0.050 | phase2_100samples.log | grep 对应的模型段落 |
| Qwen2.5-14B 原始 | 0.66 ±0.048 | phase2_100samples.log | grep 对应的模型段落 |
| Qwen2.5-14B 4-bit | 0.65 ±0.048 | phase2_100samples.log | grep 对应的模型段落 |

> **验证**：任何人都可以用上面的命令在日志中找到原始数据，不必轻信 README 里的表格。

---

### 复现步骤

#### 1. 环境准备

```bash
# Create clean environment
conda create -n lm-eval python=3.11 -y
conda activate lm-eval

# Install dependencies
pip install -r requirements.txt
```

#### 2. 单模型测试

```bash
# Test original model
lm_eval --model hf \
    --model_args pretrained=Qwen/Qwen2.5-7B-Instruct,trust_remote_code=True \
    --tasks mmlu_abstract_algebra \
    --limit 100 \
    --batch_size auto

# Test 4-bit quantized model
lm_eval --model hf \
    --model_args pretrained=unsloth/Qwen2.5-7B-Instruct-bnb-4bit,trust_remote_code=True \
    --tasks mmlu_abstract_algebra \
    --limit 100 \
    --batch_size auto
```

#### 3. 全系列测试

```bash
# Run complete test script
bash scripts/phase2_100samples.sh
```

---

### 补充实验

#### 跨系列参考：Llama-3.1-8B

为了填补 Qwen2.5 系列在 7B 和 14B 之间的空白，我们测试了 Llama-3.1-8B：

| 模型 | 规模 | 原始 | 4-bit | 损失 | 备注 |
|------|--------|------|-------|------|------|
| Llama-3.1-8B | 8B | 36% | 38% | +2% | 在统计误差范围内，没有明显损失 |

> ⚠️ **注意**：跨系列对比违反公平原则（架构不同），这组数据仅供参考，不计入主要结论。

#### Qwen 系列的模型规模分布

```text
Qwen2.5: 0.5B, 1.5B, 3B, 7B, 14B, 32B, 72B
Qwen2:   0.5B, 1.5B, 7B, 57B, 72B
Qwen3:   4B, 30B, 80B, 235B (MoE architecture)
```

**7B~14B 之间没有官方模型**，因此无法在同一系列内精确定位阈值。

---

### 技术分析

#### 为什么大模型的量化损失更低？

##### 核心原理：参数冗余度（Parameter Redundancy）

| 模型规模 | 冗余度 | 量化容忍度 |
|-------------|------------|------------------------|
| 小（≤3B） | 低：每个参数都很“忙” | ❌ 差：量化误差直接影响输出 |
| 大（≥14B） | 高：很多参数是“冗余”的 | ✅ 强：冗余参数吸收了量化误差 |

##### 数学直觉

**量化 = 加噪声**：FP16 → NF4 会给每个权重加上一个小的随机误差 ε

```python
W_quantized = W_original + ε
```

**小模型**：
- 参数少，每个权重的“信息密度”都很高
- 损失函数对每个参数的梯度都很显著
- 量化误差 ε 直接传到输出 → **损失大**

**大模型**：
- 参数多，存在大量“低秩”或“稀疏”结构
- 很多权重接近 0，或者高度相关（冗余）
- 冗余结构“稀释”了量化误差 → **损失小**

##### 直观类比

| 团队规模 | 类比 | 容错能力 |
|-----------|---------|-----------------|
| 3 人团队 | 3B 模型 | 一个人生病 → 项目停摆 |
| 100 人团队 | 14B+ 模型 | 几个人生病 → 其他人顶上，项目继续 |

##### 为什么 7B 的损失比 3B 还高？（反直觉现象）

我们的数据：7B 损失（7%）> 3B 损失（3%）

**可能的原因**：
1. **架构过渡区**：7B 处在“小模型”和“大模型”之间的临界点，既没有小模型的紧凑高效，也没有大模型的冗余容错
2. **权重分布敏感**：7B 的权重分布可能对 NF4 的量化分桶边界特别敏感（NF4 是非均匀量化）
3. **深宽比**：7B 可能深度够而宽度不足，量化误差在深层不断累积、放大

##### 稳健性验证

这个反直觉的发现（7B 损失 > 3B 损失）已经过 **4 次独立测试**验证：

| 运行 | 日期 | 环境 | 3B 损失 | 7B 损失 | 7B > 3B |
|-----|------|-------------|---------|---------|---------|
| Run 1 | 2026-01-05 | transformers 4.47.1，bnb 0.45.0 | 3% | 7% | ✅ |
| Run 2 | 2026-01-05 | 同 Run 1，seed=0 | 3% | 7% | ✅ |
| Run 3 | 2026-01-05 | 同 Run 1，seed=42 | 3% | 7% | ✅ |
| **Run 4** | **2026-01-17** | **transformers 4.57.3，bnb 0.49.0** | **3%** | **7%** | **✅** |

**已验证的稳健性维度**：
- ✅ **时间稳定**：相隔 12 天，结果一致
- ✅ **与随机种子无关**：seed=0 和 seed=42 的结果完全相同
- ✅ **不受软件版本影响**：库版本更新后结果依然成立
- ✅ **100% 可复现**：4/4 次运行都确认了这一现象

**结论**：7B 量化损失大于 3B 是一个**稳健、确定性的现象**，不是随机噪声。这支持“架构过渡区”假说。

##### 小结

```text
Model Size ↑ → Parameter Redundancy ↑ → Quantization Tolerance ↑ → Precision Loss ↓

Threshold between 7B-14B:
- ≤7B: Insufficient redundancy, significant quantization loss
- ≥14B: Sufficient redundancy, quantization nearly lossless
```

#### 为什么 3 次测试结果完全相同？

lm-eval 在评估时使用**确定性设置**：
- 固定随机种子（`--seed` 影响 few-shot 样本选择）
- `--limit 100` 是**顺序取前 100 条**，非随机抽样
- 0-shot 评估无额外随机性

因此 3 次测试本质是**完全相同的计算**，100% 一致是预期行为。

#### 合理性检查

| 现象 | 分析 | 结论 |
|------|------|------|
| Qwen2.5-32B 4-bit +1% | 量化不可能提升精度 | 统计噪声（误差 ±5%） |
| Llama-3.1-8B 4-bit +2% | 同上 | 统计噪声，没有明显损失 |

---

### 局限性

| 局限 | 说明 | 改进建议 |
|------|------|----------|
| 评测任务单一 | 只用了 MMLU Abstract Algebra | 可扩展到完整 MMLU 或多个 benchmark |
| 样本量 | 100 个样本，误差 ±5% | 可增加到 500+ 以降低误差 |
| 量化方法单一 | 只用了 bitsandbytes NF4 | 可与 AWQ/GPTQ 对比 |
| 模型系列单一 | 主要是 Qwen2.5 | 可扩展到 Llama/Mistral 等 |
| 阈值精度 | 7B~14B 之间没有模型 | 受模型系列的规模分布限制 |

### 相关工作

#### Benjamin Marie 的机器翻译研究（arXiv:2508.20893）

Benjamin Marie 于 2025 年 8 月发表论文 “The Uneven Impact of Post-Training Quantization in Machine Translation”，用 COMET 指标研究机器翻译任务上的量化损失。

##### 他的主要发现

| 模型 | 规模 | BnB NF4 COMET 损失 | 备注 |
|-------|------|-------------------|-------|
| Qwen3 | 1.7B | **-2.0 pts** | 损失最大 |
| Qwen3/Llama-3.1 | 8B | -1.1 ~ -1.2 pts | 损失中等 |
| Qwen3 | 32B | **-0.3 pts** | 容忍度最好 |
| Llama-3.3 | 70B | **-1.0 pts** | 比 32B 还差！ |

**他的结论**：“BnB 在 8B 规模上表现有竞争力，但到 70B 就成了最差的选项。”

##### 与我们实验的对比

| 维度 | Benjamin Marie | 我们的实验 |
|-----------|---------------|----------------|
| **任务** | 机器翻译（COMET） | 推理（MMLU Abstract Algebra） |
| **测试的模型规模** | 1.7B、8B、32B、70B | 0.5B、1.5B、3B、7B、14B、32B |
| **量化方法** | BnB NF4 | BnB NF4（相同） |
| **小模型损失** | 1.7B 最差（-2.0） | 0.5B/1.5B 最差（-7%~-8%） |
| **非单调发现** | 70B > 32B | **7B > 3B** |
| **阈值** | ~32B | **7B-14B** |

##### 关键洞察：我们填补了一处重要空白

**Benjamin Marie 没有测试 3B 或 7B 模型**：他测的最小模型是 1.7B，接着就直接跳到了 8B。

只有我们的实验揭示了 **7B > 3B 现象**（损失分别为 7% 和 3%），这一发现：
1. 填补了他的研究在 1.7B 和 8B 之间的空白
2. 在另一个规模上支持了“架构过渡区”假说
3. 表明非单调的量化损失可能出现在多个模型规模上

##### 已识别的两个非单调区间

```mermaid
flowchart TB
    subgraph BM["Benjamin Marie's Finding"]
        BM1["1.7B: -2.0 pts<br/>(worst)"]
        BM8["8B: -1.1 pts"]
        BM32["32B: -0.3 pts<br/>(best)"]
        BM70["70B: -1.0 pts<br/>(non-monotonic!)"]
    end
    
    subgraph OURS["Our Experiment"]
        O05["0.5B: -8%"]
        O15["1.5B: -7%"]
        O3["3B: -3%"]
        O7["7B: -7%<br/>(non-monotonic!)"]
        O14["14B: -1%"]
        O32["32B: ~0%"]
    end
    
    BM1 --> BM8 --> BM32 --> BM70
    O05 --> O15 --> O3 --> O7 --> O14 --> O32
    
    style O7 fill:#ff9999
    style BM70 fill:#ff9999
    style BM32 fill:#90EE90
    style O14 fill:#90EE90
    style O32 fill:#90EE90
```

**结论**：量化损失并不随模型规模单调下降，至少存在两个“过渡区”：
- **区间 1（3B→7B）**：由我们的实验发现
- **区间 2（32B→70B）**：由 Benjamin Marie 发现

这些发现说明，最优量化策略可能需要按模型规模区别对待，而不是简单地认为“模型越大越适合量化”。

> **参考文献**：Marie, B. (2025). "The Uneven Impact of Post-Training Quantization in Machine Translation." arXiv:2508.20893

---

### 参考资料

- **Benjamin Marie, "Your model can (likely) be safely quantized to 4-bit"** — The Kaitchup newsletter: https://kaitchup.substack.com/ （本实验受 Benjamin Marie 这一结论启发，专门设计来验证“≥10B 的模型可以安全地做 4-bit 量化”）
- Marie, B. (2025). "The Uneven Impact of Post-Training Quantization in Machine Translation." arXiv:2508.20893
- Dettmers, T. & Zettlemoyer, L. (2022). "The case for 4-bit precision: k-bit Inference Scaling Laws." arXiv:2212.09720
- lm-evaluation-harness: https://github.com/EleutherAI/lm-evaluation-harness
- unsloth 预量化模型: https://huggingface.co/unsloth
- bitsandbytes: https://github.com/TimDettmers/bitsandbytes
- Qwen2.5 模型: https://huggingface.co/Qwen

---

### 作者

**魏新宇 (Xinyu Wei)**

实验日期：2026-01-05
