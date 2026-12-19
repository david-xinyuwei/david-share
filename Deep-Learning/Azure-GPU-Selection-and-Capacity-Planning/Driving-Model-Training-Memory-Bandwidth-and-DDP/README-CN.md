# 端到端智驾模型训练：DDP、显存带宽与 A100、H100、H200 的选择

[![示例：CPU 实跑，2026 年 12 月 19 日](https://img.shields.io/badge/example-run%20on%20CPU%2C%2019%20Dec%202026-2E7D32)](runs/2026-12-19-cpu/)
[![PyTorch 2.16.0 与 ONNX Runtime 1.32.0](https://img.shields.io/badge/PyTorch%202.16.0%20%2B%20ONNX%20Runtime%201.32.0-EE4C2C)](example/requirements.txt)
[![GPU 分析：按公开数字推算，未做性能分析](https://img.shields.io/badge/GPU%20analysis-arithmetic%2C%20not%20profiled-087A80)](evidence/summary.json)
[![GPU：A100、H100、H200](https://img.shields.io/badge/GPUs-A100%20%7C%20H100%20%7C%20H200-76B900)](#结果-6按规格看-a100h100-和-h200)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

[English](README.md) · 返回 [Azure-GPU-Selection-and-Capacity-Planning 总览](../README_CN.md)

**作者**：魏新宇（Xinyu Wei）| AI Global Black Belt at Microsoft

## 目的

训练 UniAD 这类端到端智驾模型的团队，要在 A100、H100、H200 之间选卡。从 A100 换到 H100，稠密 BF16 算力涨 3.2 倍，显存带宽只涨 1.6 倍：训练的一步是在等算力还是在等显存，决定了能吃到哪个倍数。本章用一个小例子（4 个像素的摄像头画面进去，方向盘角度出来）走完单进程训练、两进程的 DistributedDataParallel（DDP，分布式数据并行）、张量并行、导出 ONNX、ONNX Runtime 推理和 INT8 量化，全部在 CPU 上实跑；再根据英伟达的规格和 UniAD 自己的文档、代码、权重文件，算清 UniAD 的显存花在哪里、它的哪些运算在哪张卡上受显存带宽限制。后半部分是按公开数字做的算术，不是 GPU 上的性能分析。

七个主题：

1. 一个进程训练一步，以及两个进程用 DDP 训练同一步。
2. 不切数据而切权重：张量并行。
3. 训好的权重怎么上车：导出 ONNX、ONNX Runtime 推理、INT8。
4. 训练中各类运算的每字节运算次数，对照 A100 和 H100 的分界线。
5. UniAD 每张卡约 50 GB 显存的去处。
6. 按规格选 A100、H100 或 H200，以及从外部判断瓶颈的方法。
7. 公开端到端智驾模型的训练用卡，以及开源工具链和许可证。

结果 1 到 7 按顺序讲。操作步骤先跑算术和离线测试，再在你自己的 CPU 上跑 6 个程序。

```mermaid
flowchart TB
  subgraph DATA["贯穿全文的例子"]
    direction LR
    IN["4 帧画面，每帧 4 个像素<br/>车道中心所在的像素为 1"]
    Y["司机的方向盘角度<br/>-20、-10、10、20 度"]
  end
  subgraph TRAIN["训练：PyTorch 2.16.0，CPU"]
    direction LR
    ONE["train_one.py<br/>1 个进程，Linear 4 到 1<br/>SGD 训 30 步"]
    DDP["train_ddp.py<br/>2 个进程，DDP<br/>all-reduce 求梯度平均"]
    TP["split_w.py<br/>2 个进程各存 2 个权重<br/>all-reduce 把两半相加"]
  end
  subgraph CAR["上车：ONNX Runtime 1.32.0，CPU"]
    direction LR
    EXP["export_onnx.py<br/>steer.onnx，1 个 Gemm"]
    INF["infer.py<br/>一帧进，角度出"]
    Q["quantize_int8.py<br/>INT8 权重"]
  end
  DATA --> ONE
  ONE --> DDP
  DDP -- "steer.pt" --> TP
  DDP -- "steer.pt" --> EXP
  EXP -- "steer.onnx" --> INF
  EXP -- "steer.onnx" --> Q
```

图上画的是：[example/](example/) 里的 6 个程序，按 [run_all.sh](example/run_all.sh) 运行的顺序排列，箭头上是它们之间传递的文件。`train_ddp.py` 把训好的权重存成 `steer.pt`，`split_w.py` 和 `export_onnx.py` 读它；`export_onnx.py` 写出 `steer.onnx`，`infer.py` 和 `quantize_int8.py` 读它。每个框都在 2026 年 12 月 19 日用 CPU 跑过。这是按本目录的程序画的原创示意图。

开始前要知道五件事。6 个程序跑在一台 32 vCPU 的机器上（WSL2，Ubuntu 24.04，Python 3.12.3，PyTorch 2.16.0+cpu，ONNX 1.23.2，ONNX Runtime 1.32.0），通信后端是 gloo；换到 GPU 上，代码只差后端换成 nccl 和设备。结果 4 到 6 是按英伟达产品页、性能指南以及 UniAD 的文档、配置和代码做的算术：没有用 GPU，所以「受显存带宽限制」这个结论是推断。GPU 规格都取 SXM 版（A100 80GB SXM、H100 SXM、H200 SXM）；英伟达给 H100、H200 列的 BF16 是带稀疏的值，本章用的稠密值是它的一半。UniAD 引用的是 v2.0 分支的 commit `609ee083`，第一阶段权重从 Hugging Face 下载后计数（765,335,380 字节，不放进本仓库）。资料读于 2026 年 12 月 18 日和 19 日；本页每一句引文都收在 [evidence/sources.json](evidence/sources.json)，附网址、读取时间和所读内容的 SHA-256。

## 实现效果

七个结果，按主题的顺序：

1. 一个进程：第 1 步的梯度是 [10.0, 5.0, -5.0, -10.0]，30 步后权重是 [-20.0, -10.0, 10.0, 20.0]，正是司机的角度。两个进程用 DDP：每个进程只看 4 段录像中的 2 段，各自算出不同的梯度 [20.0, 0.0, -10.0, 0.0] 和 [0.0, 10.0, 0.0, -20.0]；all-reduce 求平均后等于单进程的梯度，所以两个进程最后的权重和单进程一样。UniAD 官方训练用的也是 DistributedDataParallel。
2. 张量并行：每个进程只存 4 个权重中的 2 个，各算出每个和的一半，[0.0, -5.0] 和 [10.0, 5.0]；一次 all-reduce 相加得到 [10.0, 0.0]，和整个模型的答案相同。
3. 导出的 ONNX 文件里是一个 Gemm 算子，权重 [-20.0, -10.0, 10.0, 20.0]。ONNX Runtime 对三帧给出 10.0、0.0、-20.0 度，在那台 CPU 上每帧 8.7 微秒。INT8 把权重存成 [-127, -64, 64, 127]，共用一个缩放系数 0.1575，10 度那一帧变成 10.0787 度。
4. A100 的分界线是每字节 153 次运算，H100 是 295（稠密 BF16 算力除以显存带宽）。英伟达举的例子都远在两条线下面：ReLU 0.25，层归一化不到 10。用同样的算法按 BF16 算，UniAD BEV 编码器的线性层是 128 和 170：在 H100 上连它们也落在线下，等的是显存。UniAD 公开的训练方案是 FP32，按 PyTorch 的默认设置这些层跑在 FP32 CUDA core 上，在那里它们高于分界线；激活和归一化两种情况下都在线下。这是算术推断，没有做性能分析。
5. UniAD 第一阶段的权重文件里有 100,064,714 个数；权重、梯度和 AdamW 状态加起来最多 1.6 GB，而 UniAD 文档给的是每张卡约 50 GB。把一段录像从 5 帧减到 3 帧，显存省约 20 GB，每帧约 10 GB：显存跟着为反向传播留下的相机帧走，不跟着权重走。
6. 从 A100 换到 H100，稠密 BF16 算力涨 3.2 倍，显存带宽涨 1.6 倍，容量都是 80 GB。H200 的算力和 H100 一样，显存 141 GB、带宽 4.8 TB/s，是 A100 带宽的 2.4 倍。同一步 BF16 训练在 H100 上比 A100 快 1.6 倍左右，说明卡在显存带宽；快到 3.2 倍左右，才是卡在算力。
7. 按各自的文档和论文，UniAD 用 8 张 A100 训练，VAD 用 8 张 RTX 3090，SparseDrive 用 8 张 RTX 4090，DiffusionDrive 用 8 张 4090；四份原文都没有提到 H100。Apollo、Autoware、openpilot 跑在车上，MMDetection3D 和 UniAD 用来训练模型，CARLA 做仿真，nuScenes 是数据，许可证 CC BY-NC-SA 4.0，限非商业使用。

<img src="images/flops-per-byte-a100-h100.png" width="900" alt="对数横轴上的横条，横轴是每读写 1 字节显存做的运算次数，A100 在 153、H100 在 295 各有一条虚线。两条线以下：本章例子 0.19、ReLU 0.25、batch 为 1 的线性层 1、最大池化 2.25、层归一化不到 10、BEV 编码器 256 到 256 的线性层（40,000 个格子）128。两条线之间：BEV 编码器 256 到 512 的前馈层 170。两条线以上：英伟达 batch 为 512 的线性层 315。">

图上画的是：结果 4。每根横条是一种运算的每字节运算次数，横条停在某条虚线左边，就表示它在那张卡上受显存带宽限制。来自英伟达表 1 的几根是它给的 FP16 数值；两根 BEV 编码器的横条用同样的算法，按 UniAD 第一阶段编码器的尺寸、BF16 计算；本章例子是 FP32。这是 [make_figures.py](make_figures.py) 从 [evidence/summary.json](evidence/summary.json) 画出的原创图表，图里没有一个数是在 GPU 上量的。

这些结果的出处：结果 1 到 3 的输出是 [runs/2026-12-19-cpu/](runs/2026-12-19-cpu/) 里的文件，由 [example/run_all.sh](example/run_all.sh) 在 2026 年 12 月 19 日写出；[runs/2026-12-19-fresh-venv/run.json](runs/2026-12-19-fresh-venv/run.json) 记录了用 [example/requirements.txt](example/requirements.txt) 新建虚拟环境、把同样的程序再跑一遍的结果。结果 5 的权重计数在 [runs/2026-12-19-uniad-checkpoint/](runs/2026-12-19-uniad-checkpoint/)。英伟达的规格和性能指南、UniAD commit `609ee083` 的文档、配置和代码、PyTorch 2.16 的文档、三篇论文、各开源项目在 GitHub 上的登记以及 nuScenes 的页面，引文都在 [evidence/sources.json](evidence/sources.json)。[roofline.py](roofline.py) 从这两处算出所有推导出的数，写进 [evidence/summary.json](evidence/summary.json)，[tests/test_chapter.py](tests/test_chapter.py) 负责核对。

### 结果 1：一个进程和两个进程（DDP）训练出同样的权重

例子里有 4 帧画面，来自 4 段行车录像，每帧 4 个像素，车道中心所在的像素为 1。司机在这 4 帧打的方向盘角度是 -20、-10、10、20 度，负数是向左。模型是一个不带偏置的线性层：角度等于像素乘 4 个权重再相加，权重从 0 开始。[train_one.py](example/train_one.py) 用均方误差、学习率 1.0 的 SGD 训 30 步：

```bash
python train_one.py
```

```text
gradient at step 1 [10.0, 5.0, -5.0, -10.0]
weights after step 1 [-10.0, -5.0, 5.0, 10.0]
weights after step 2 [-15.0, -7.5, 7.5, 15.0]
weights after step 3 [-17.5, -8.75, 8.75, 17.5]
weights after step 30 [-20.0, -10.0, 10.0, 20.0]
```

第一个权重的梯度是 2 × (0 − (−20)) × 1 ÷ 4 = 10：误差 20 度，平方求导乘 2，乘像素值 1，再除以 4 帧。SGD 用权重减去梯度乘学习率，所以第 1 步后权重变成 [-10, -5, 5, 10]，最后停在司机的角度上。

[train_ddp.py](example/train_ddp.py) 是同一个程序改了三处：第 7 行建立进程组，第 28 行用 `DistributedSampler` 把 4 段录像分给两个进程，第 34 行用 `DistributedDataParallel` 把模型包起来。`torchrun` 启动两个进程；CPU 上它们通过 gloo 通信，GPU 上通过 nccl。

```bash
torchrun --nproc_per_node=2 train_ddp.py
```

```text
[process 0] got clips [1, 3]
[process 1] got clips [2, 4]
[process 0] own gradient [20.0, 0.0, -10.0, 0.0]
[process 1] own gradient [0.0, 10.0, 0.0, -20.0]
[process 0] gradient after sync [10.0, 5.0, -5.0, -10.0]
[process 1] gradient after sync [10.0, 5.0, -5.0, -10.0]
[process 0] weights after step 1 [-10.0, -5.0, 5.0, 10.0]
[process 1] weights after step 1 [-10.0, -5.0, 5.0, 10.0]
[process 0] weights after step 2 [-15.0, -7.5, 7.5, 15.0]
[process 1] weights after step 2 [-15.0, -7.5, 7.5, 15.0]
[process 0] weights after step 3 [-17.5, -8.75, 8.75, 17.5]
[process 1] weights after step 3 [-17.5, -8.75, 8.75, 17.5]
[process 0] weights after step 30 [-20.0, -10.0, 10.0, 20.0]
[process 1] weights after step 30 [-20.0, -10.0, 10.0, 20.0]
[process 0] 2 new frames, each process alone [10.0, 0.0]
[process 1] 2 new frames, each process alone [10.0, 0.0]
saved steer.pt
```

`DistributedSampler` 隔一段取一段：进程 0 拿到第 1、3 段，进程 1 拿到第 2、4 段。每个进程只用自己的两段算梯度，DDP 的 all-reduce 再把两份梯度求平均：第一个权重是 (20 + 0) ÷ 2 = 10，和一个进程看全部 4 段算出的一样。PyTorch 的 DDP 说明原文：“When gradients in one bucket are all ready, the Reducer kicks off an asynchronous allreduce on that bucket to calculate mean of gradients across all processes.” 两个进程随后做同样的一步更新，两份模型始终一模一样，任何一个都能单独回答新的画面。

UniAD 也是这样训练的。它的启动脚本 `tools/uniad_dist_train.sh` 用 `torchrun` 启动，每台机器最多 8 个进程（第 10–11 行、第 25–33 行）；`tools/train.py` 对这种启动方式设 `distributed = True`（第 161–165 行）；`mmdet_train.py` 用 `MMDistributedDataParallel` 包装模型（第 66–74 行），mmcv 1.6.1 里它的定义是“class MMDistributedDataParallel(DistributedDataParallel):”。PyTorch 也建议即使只有一台机器也用 DDP，而不是 `DataParallel`：“It is recommended to use DistributedDataParallel, instead of this class, to do multi-GPU training, even if there is only a single node.”

### 结果 2：张量并行把权重切开，再把两半相加

DDP 让每个进程都放一份完整的模型。一层大到一张卡放不下时，就把权重切开。[split_w.py](example/split_w.py) 读入训好的权重，进程 0 只留前 2 个，进程 1 只留后 2 个，各自对两帧新画面 [0, 0, 1, 0] 和 [0, 0.5, 0.5, 0] 算出自己那一部分：

```bash
torchrun --nproc_per_node=2 split_w.py
```

```text
[process 0] holds weights [-20.0, -10.0], half result [0.0, -5.0]
[process 1] holds weights [10.0, 20.0], half result [10.0, 5.0]
[process 0] after adding [10.0, 0.0]
[process 1] after adding [10.0, 0.0]
```

第二帧在进程 0 上是 0.5 × (−10) = −5，在进程 1 上是 0.5 × 10 = 5；第 22 行的 all-reduce 把两者加成 0，和结果 1 里完整模型给出的 [10.0, 0.0] 相同。任何一半单独都不是答案，所以这一层要等 all-reduce 返回才能把输出往下传：张量并行在每个被切开的层里都要交换数据，DDP 每一步只交换一次梯度。

### 结果 3：导出 ONNX、用 ONNX Runtime 推理、量化成 INT8

[export_onnx.py](example/export_onnx.py) 把 `steer.pt` 转成 `steer.onnx`，[infer.py](example/infer.py) 用 ONNX Runtime 运行它，[quantize_int8.py](example/quantize_int8.py) 把权重存成 8 位整数：

```bash
python export_onnx.py
python infer.py
python quantize_int8.py
```

```text
[torch.onnx] Obtain model graph for `Linear(in_features=4, out_features=1, bias=False)` with `torch.export.export(..., strict=False)`...
[torch.onnx] Obtain model graph for `Linear(in_features=4, out_features=1, bias=False)` with `torch.export.export(..., strict=False)`... [OK]
[torch.onnx] Run decompositions...
[torch.onnx] Run decompositions... [OK]
[torch.onnx] Translate the graph into ONNX...
[torch.onnx] Translate the graph into ONNX... [OK]
[torch.onnx] Optimize the ONNX graph...
[torch.onnx] Optimize the ONNX graph... [OK]
operator Gemm
weights [-20.0, -10.0, 10.0, 20.0]
```

```text
frame [0, 0, 1, 0] -> steering 10.0 degrees
frame [0, 0.5, 0.5, 0] -> steering 0.0 degrees
frame [1, 0, 0, 0] -> steering -20.0 degrees
10000 frames in a row: 8.7 microseconds per frame on average
```

```text
operators ['DynamicQuantizeLinear', 'Mul', 'MatMulInteger', 'Cast', 'Mul']
weight_Transposed_scale [0.15748031437397003]
weight_Transposed_zero_point [0]
weight_Transposed_quantized [-127, -64, 64, 127]
INT8: frame [0, 0, 1, 0] -> steering 10.0787 degrees
INT8: frame [0, 0.5, 0.5, 0] -> steering 0.0 degrees
INT8: frame [1, 0, 0, 0] -> steering -20.0 degrees
```

导出的文件把 4 个训好的权重放在一个 Gemm（矩阵乘）算子里。每帧耗时每次运行都不同：这里是 8.7 微秒，在新环境里第二次运行是 10.5 微秒。INT8 给权重共用一个缩放系数：最大的权重 20 对应 127，所以缩放系数是 20 ÷ 127 = 0.1575。权重 10 变成 10 ÷ 0.1575 = 63.5，取整为 64，64 × 0.1575 = 10.0787，于是 10 度那一帧多出 0.0787 度。每个 INT8 权重占 1 字节，FP32 占 4 字节。

### 结果 4：训练中各类运算的每字节运算次数，对照 A100 和 H100 的分界线

英伟达性能指南给出的判断规则：“an algorithm is math limited on a given processor if the algorithm’s arithmetic intensity is higher than the processor’s ops:byte ratio. Conversely, an algorithm is memory limited if its arithmetic intensity is lower than the processor’s ops:byte ratio.” 运算强度（arithmetic intensity）是一种运算每从显存读写 1 字节做多少次运算；ops:byte 是 GPU 每秒的峰值运算次数除以每秒能读写的显存字节数，也就是这条分界线。[roofline.py](roofline.py) 按英伟达产品页算出这些分界线：

```bash
python roofline.py
```

```text
GPU       BF16 TFLOPS (dense)  FP32 TFLOPS  bandwidth TB/s  memory GB  ops:byte BF16  ops:byte FP32
A100 SXM  312                  19.5         2.039           80         153            9.6
H100 SXM  989.5                67           3.35            80         295            20.0
H200 SXM  989.5                67           4.8             141        206            14.0
H100 over A100: BF16 compute 3.2x, memory bandwidth 1.6x, memory capacity 1.0x
H200 over A100: BF16 compute 3.2x, memory bandwidth 2.4x, memory capacity 1.8x
H200 over H100: BF16 compute 1.0x, memory bandwidth 1.4x, memory capacity 1.8x
NVIDIA Table 1, FLOPs per byte (FP16): ReLU 0.25, max pooling 2.25, layer normalization < 10, linear batch 1: 1, linear batch 512: 315
Same counting, BEV encoder over 40,000 cells (BF16): linear 256 to 256: 128, feed-forward 256 to 512: 170
This chapter's example, one frame in FP32: 7 FLOPs / 36 bytes = 0.19 FLOPs per byte
UniAD stage-1 checkpoint: 100,064,714 numbers; weights + gradients + AdamW states at most 1.6 GB (1.1 GB with the frozen image backbone)
UniAD, per GPU: stage 1 about 50 GB with 5 frames, about 30 GB with 3: about 10 GB per frame; stage 2 about 17 GB
```

H100 的分界线是 989.5 ÷ 3.35 = 每字节 295 次，A100 是 312 ÷ 2.039 = 153 次。H100 的算力涨得比带宽快，分界线右移：要让 H100 忙起来，一种运算每字节要做的运算次数大约是 A100 的两倍。

英伟达的表 1（“Limiters assume FP16 data and an NVIDIA V100 GPU.”）列出 ReLU 每字节 0.25 次、最大池化 2.25 次、层归一化不到 10 次，并写道“many common operations have low arithmetic intensities”。这些在三张卡上都远低于分界线。线性层是运算强度最高的一类，具体多少取决于尺寸。一个 m × k 的输入乘 k × n 的权重，做 2mkn 次运算；每个操作数读一次、结果写一次，BF16 下要读写 2(mk + kn + mn) 字节。用这个算法，英伟达自己的 512 × 1024 × 4096 正好得 315，batch 为 1 时得 1。UniAD 第一阶段的 BEV 编码器有 6 层，作用在 200 × 200 的网格上，也就是 40,000 个格子，每个格子 256 个数，前馈层宽 512（`base_track_map.py` 第 38–43 行、第 167 行、第 189 行）。它 256 到 256 的线性层每字节 128 次，256 到 512 的前馈层 170 次。在 A100 上前馈层高于分界线；在 H100 上两者都低于分界线，所以在 H100 上编码器里最大的矩阵乘也在等显存。本章的例子每帧做 7 次运算（4 次乘法、3 次加法），读写 36 字节（4 个像素、4 个权重、1 个结果，各 4 字节），每字节 0.19 次。

上面的分界线对应 Tensor Core 上的 BF16 或 FP16 训练。UniAD 的两个配置文件里没有 fp16 设置，所以它公开的训练方案用的是 FP32，PyTorch 版本是 2.0.1（`docs/INSTALL.md` 第 12 行）。FP32 的矩阵乘用不用 Tensor Core（即 TF32）由 PyTorch 的设置决定，它的 CUDA 说明原文：“The flag below controls whether to allow TF32 on matmul. This flag defaults to False”（从 PyTorch 1.12 起），“The flag below controls whether to allow TF32 on cuDNN. This flag defaults to True.”。所以默认情况下，编码器的线性层跑在 FP32 CUDA core 上，图像主干的卷积按 TF32 算。在 FP32 CUDA core 上，分界线是 A100 的 9.6（19.5 TFLOPS）和 H100 的 20.0（67 TFLOPS），每种运算读写的字节是 BF16 的两倍：线性层是每字节 64 和 85 次，高于这两条线，激活和归一化仍远低于它们。改用混合精度训练，线性层又回到 H100 的 BF16 分界线以下。

局限：这个算法假设每个操作数在显存和芯片之间只走一趟，没有算缓存、算子融合、注意力、图像主干和读数据。它说明一种运算落在分界线哪一侧；一步训练的时间到底怎么分，只有在 GPU 上用性能分析工具才看得到。

### 结果 5：UniAD 的显存跟着相机帧走，不跟着权重走

UniAD 文档给出了两个训练阶段每张卡的显存，用的是 8 张 A100：

- “The first-stage training takes ~ 50 GB GPU memory, ~ 2 days for 6 epochs on 8 A100 GPUs.”
- “To save GPU memory, you can change `queue_length=5` to `3` which will slightly degrade the tracking performance. Then the training would take ~30 GB GPU memory and is affordable for `V100 GPUs (32GB version)`.” 30 GB 能放进 32 GB 的卡，说明这些数都是每张卡的显存。
- “The second-stage training takes ~ 17 GB GPU memory, ~ 4 days for 20 epochs on 8 A100 GPUs.”

[uniad_params.py](uniad_params.py) 数出官方发布的第一阶段权重文件里有多少个数（用 `weights_only=True` 读取，文件里的代码不会执行）：

```bash
python uniad_params.py uniad_base_track_map.pth
```

```text
file uniad_base_track_map.pth, sha256 73cd9134feebae2ac42f6f30d651f4fc20247fee2b399bdf05d67386264907ad
torch 2.16.0+cpu
top-level keys ['meta', 'optimizer', 'state_dict']
floating-point numbers in state_dict: 100,064,714, 0.40 GB
  img_backbone: 44,410,238
  seg_head: 28,987,418
  pts_bbox_head: 21,804,837
  img_neck: 3,278,592
  query_interact: 659,968
  memory_bank: 461,568
  query_embedding: 461,312
  reference_points: 771
  criterion: 10
at 16 bytes per number (FP32 weight 4 + gradient 4 + two AdamW states 8): 1.6 GB
with img_backbone frozen (4 bytes for its numbers, 16 for the rest): 1.1 GB
```

文件的 SHA-256 和 Hugging Face 登记的一致。每个数按 16 字节算，权重、梯度和 AdamW 的两份状态最多 1.6 GB，约占 50 GB 的 3%；第一阶段冻结了图像主干（`freeze_img_backbone=True`，`base_track_map.py` 第 113 行），实际是 1.1 GB。其余约 48 GB，按我们对 UniAD 代码的理解，主要是前向传播为反向传播留下的中间结果。一张卡上的一步训练是 1 个样本（`samples_per_gpu=1`，第 484 行），即一段 5 帧的录像（`queue_length = 5`，第 49 行），nuScenes 有 6 个摄像头：一共 30 张相机画面。`forward_track_train` 把这段录像的每一帧都送进 `_forward_single_frame_train`（`uniad_track.py` 第 511、535、554 行），第一阶段的 BEV 编码器带着梯度运行（第 347–349 行），所以 5 帧的中间结果都要留在显存里，直到反向传播。PyTorch 的 autograd 说明原文：“Some operations need intermediary results to be saved during the forward pass in order to execute the backward pass.” UniAD 自己的数字给出了量级：5 帧减到 3 帧省约 20 GB，每帧约 10 GB，而整个权重一侧最多只有 1.6 GB。

第二阶段训练的模块更多，却只要约 17 GB。它一段录像 3 帧（`base_e2e.py` 第 41 行），冻结了图像主干、neck 和 BEV 编码器（第 106–109 行），冻结的编码器放在 `torch.no_grad()` 里运行（`uniad_track.py` 第 343–346 行）。PyTorch 对 no_grad 的说明是：“will reduce memory consumption for computations that would otherwise have requires_grad=True”。占显存的是要留给反向传播的帧；不带梯度运行的帧占得少得多。

<img src="images/uniad-gpu-memory.png" width="900" alt="每张卡显存的横条。第一阶段每个样本 5 帧：约 50 GB，其中红色部分最多 1.6 GB，是权重、梯度和 AdamW 状态，其余为蓝色。第一阶段 3 帧：约 30 GB，红色部分相同。第二阶段 3 帧、BEV 编码器冻结：约 17 GB，灰色，未拆分。一条虚线标出 80 GB，即一张 A100 或 H100。">

图上画的是：UniAD 给出的三个近似显存数，红色是第一阶段权重文件对应的权重一侧。拆分是按权重计数做的算术，不是在 GPU 上量的显存；第二阶段的权重文件没有计数，所以那根横条没有拆。原创图表，由 [make_figures.py](make_figures.py) 画出。

### 结果 6：按规格看 A100、H100 和 H200

| GPU（SXM） | 稠密 BF16 TFLOPS | FP32 TFLOPS | 显存带宽 | 显存 | 分界线（BF16，每字节运算次数） |
|---|---|---|---|---|---|
| A100 80GB SXM | 312 | 19.5 | 2,039 GB/s | 80 GB HBM2e | 153 |
| H100 SXM | 989.5（带稀疏 1,979） | 67 | 3.35 TB/s | 80 GB | 295 |
| H200 SXM | 989.5（带稀疏 1,979） | 67 | 4.8 TB/s | 141 GB HBM3e | 206 |

<img src="images/a100-h100-h200.png" width="900" alt="以 A100 SXM 为 1 的分组柱状图。稠密 BF16 算力：A100 1.0 倍、312 TFLOPS，H100 3.2 倍、989.5，H200 3.2 倍、989.5。显存带宽：A100 1.0 倍、2.039 TB/s，H100 1.6 倍、3.35，H200 2.4 倍、4.8。显存容量：A100 1.0 倍、80 GB，H100 1.0 倍、80，H200 1.8 倍、141。">

图上画的是：上表以 A100 为 1 的倍数。英伟达写 H200 有“nearly double the capacity of the NVIDIA H100 GPU with 1.4X more memory bandwidth”，并注明 H200 的规格是初步数据。原创图表，由 [make_figures.py](make_figures.py) 画出。

一步受显存带宽限制的训练，从 A100 换到 H100 最多快 1.6 倍；受算力限制的，BF16 最多快 3.2 倍，FP32 在 CUDA core 上最多快 3.4 倍（67 ÷ 19.5）。要知道是哪一种，就在两种卡上跑同一步训练（同样的 batch、精度和软件），比较每步时间。快 1.6 倍左右，指向显存带宽；接近算力的倍数，指向算力；明显不到 1.6 倍，说明时间花在 GPU 的显存和算力之外，比如读数据、卡间通信或 CPU。从 H100 换到 H200，算力不变、带宽涨 1.4 倍，快了 1.4 倍左右的那一步就是在等显存。结果 5 给了选 H200 的第二个理由：每帧约 10 GB，录像加长或每张卡多放一个样本，UniAD 第一阶段的 50 GB 就会往上涨，141 GB 让一张卡放得下。这两条判断都是按规格做的推断，我们没有实测。

### 结果 7：公开端到端模型的训练用卡与开源工具链

| 模型 | 训练用卡（作者原文） | 出处 |
|---|---|---|
| UniAD | “~ 2 days for 6 epochs on 8 A100 GPUs”（第一阶段） | UniAD `docs/TRAIN_EVAL.md` |
| VAD | “VAD is trained for 60 epochs on 8 NVIDIA GeForce RTX 3090 GPUs with batch size 1 per GPU.” | arXiv 2303.12077 |
| SparseDrive | “All experiments are conducted on 8 NVIDIA RTX 4090 24GB GPUs.” | arXiv 2405.19620 |
| DiffusionDrive | “DiffusionDrive is trained on navtrain split from scratch for 100 epochs with AdamW optimizer on 8 NVIDIA 4090 GPUs with total batch size of 512” | arXiv 2411.15139 |

四份原文都没有提到 H100。这是作者报告的训练配置，不是对业界用卡的统计。

| 项目 | 自我介绍（原文） | 在工具链里的位置 | 许可证 |
|---|---|---|---|
| [Apollo](https://github.com/ApolloAuto/apollo) | “An open autonomous driving platform” | 车上运行的软件；`modules` 目录下有 perception、prediction、planning、control | Apache-2.0 |
| [Autoware](https://github.com/autowarefoundation/autoware) | “Autoware is the world's leading open-source autonomous driving framework.” | 车上运行的软件 | Apache-2.0 |
| [openpilot](https://github.com/commaai/openpilot) | “openpilot is an operating system for robotics.” | 车上的驾驶辅助 | MIT |
| [MMDetection3D](https://github.com/open-mmlab/mmdetection3d) | “MMDetection3D is an open source object detection toolbox based on PyTorch, towards the next-generation platform for general 3D detection.” | 训练代码；UniAD 安装 `mmdet3d==1.0.0rc6` | Apache-2.0 |
| [UniAD](https://github.com/OpenDriveLab/UniAD) | “[CVPR 2023 Best Paper Award] Planning-oriented Autonomous Driving” | 训练代码，端到端 | Apache-2.0 |
| [CARLA](https://github.com/carla-simulator/carla) | “CARLA is an open-source simulator for autonomous driving research.” | 仿真 | MIT |
| [nuScenes](https://www.nuscenes.org/nuscenes) | 数据来自“(6 cameras, 1 LIDAR, 5 RADAR, GPS, IMU)”；“the cameras run at 12Hz” | 训练数据 | CC BY-NC-SA 4.0：“available for non-commercial use subject to the Terms of Use below.” |

代码许可证按 GitHub 在 2026 年 12 月 19 日的登记；nuScenes 的许可证出自它的[使用条款](https://www.nuscenes.org/terms-of-use)。用 nuScenes 训出的模型要放进产品之前，先看数据条款。

### 耗时与费用

| 阶段 | 在哪里运行 | 耗时 | 费用 |
|---|---|---|---|
| 6 个程序，`example/run_all.sh`，2026 年 12 月 19 日 | 一台 32 vCPU 的机器，WSL2，Ubuntu 24.04，无 GPU | 23 秒；第二次运行 22 秒 | 不用 GPU，没有 Azure 费用 |
| `pip install -r example/requirements.txt` 装进新的虚拟环境 | 同一台机器 | 40 秒 | 无 |
| `uniad_params.py` 计数下载好的权重文件（765,335,380 字节） | 同一台机器 | 下载后 19 秒 | 无 |
| 阅读英伟达页面、UniAD 代码、论文和各项目页面，2026 年 12 月 18 日和 19 日 | 我们的工作站 | 未记录 | 无 |
| 操作步骤第 1 步：`roofline.py` 与离线测试 | 你的机器，Python 3.9 或更高 | 不到 1 秒 | 无 |

### 本章没有覆盖的内容

没有用 GPU。UniAD 和其他 BEV 模型的训练都没有在 A100、H100、H200 上计时或做性能分析，所以结果 4 到 6 是按公开数字做的算术，结果 6 里按提速倍数判断瓶颈的方法也没有实测过。第二阶段的权重文件没有计数。例子只有 4 个权重：它演示 DDP、张量并行、导出和量化是怎么工作的，不代表它们的速度。跨机器通信、读数据和图像主干都没有分析。

## 操作步骤

第 1 步只需要 Python；第 2、3 步在 CPU 上跑 6 个程序；第 4、5 步可选。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约耗时 |
|---|---|---|---|---|
| 1 | 你的机器，Python 3.9+ | 算术和离线测试 | `python roofline.py` 和 `python -m unittest discover -s tests -v` | 不到 1 秒 |
| 2 | Linux 或 WSL2，Python 3.12 | 建虚拟环境，装 CPU 版 PyTorch 2.16.0、ONNX 和 ONNX Runtime | `pip install -r example/requirements.txt` | 40 秒 |
| 3 | 同上 | 跑 6 个程序 | `bash example/run_all.sh out` | 23 秒 |
| 4 | 同上，可选 | 数 UniAD 第一阶段权重文件里的数 | `python uniad_params.py uniad_base_track_map.pth` | 下载 765 MB 后 19 秒 |
| 5 | 装有 matplotlib 的机器，可选 | 重画三张图 | `python make_figures.py` | 几秒 |

**前提条件。** Git。第 1 步要 Python 3.9 或更高（只用标准库）。第 2 到 4 步要 Linux 或 WSL2，带 Python 3.12 和 `python3-venv`；这些程序是在 WSL2 的 Ubuntu 24.04 上跑的。第 2 到 4 步要从网上下载 Python 包和权重文件；所有步骤都不需要 GPU，也不需要 Azure 订阅。

### 1. 运行算术与离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning
cd Deep-Learning/Azure-GPU-Selection-and-Capacity-Planning/Driving-Model-Training-Memory-Bandwidth-and-DDP
python roofline.py
python -m unittest discover -s tests -v
```

`python roofline.py` 打印的内容就是结果 4 里的那一段。测试最后输出 `Ran 16 tests` 和 `OK`：它们核对保存的输出和本页一致，每个推导出的数都能从 [evidence/sources.json](evidence/sources.json) 和 `runs/` 里的输出算出来，本页每一句引文都在那个文件里。

### 2. 安装 CPU 版 PyTorch、ONNX 和 ONNX Runtime

在同一个目录下：

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r example/requirements.txt
```

pip 输出的最后一行以 `Successfully installed` 开头，列出 `torch-2.16.0+cpu`、`onnx-1.23.2`、`onnxruntime-1.32.0` 和 `onnxscript-0.7.2`；[requirements.txt](example/requirements.txt) 从 PyTorch 的 CPU 源安装。

### 3. 运行 6 个程序

```bash
bash example/run_all.sh out
for f in 01_train_one 02_train_ddp 03_split_w 04_export_onnx 06_quantize_int8; do
  cmp -s out/$f.txt runs/2026-12-19-cpu/$f.txt && echo "$f same as the saved run"
done
```

预期输出：

```text
01_train_one exit=0
02_train_ddp exit=0
03_split_w exit=0
04_export_onnx exit=0
05_infer exit=0
06_quantize_int8 exit=0
RUN_ALL=PASS
01_train_one same as the saved run
02_train_ddp same as the saved run
03_split_w same as the saved run
04_export_onnx same as the saved run
06_quantize_int8 same as the saved run
```

`out/` 里就是结果 1 到 3 的各个输出；`out/05_infer.txt` 和保存的运行相比只有每帧耗时不同。想一个一个地跑，就进入 `example/`，按结果 1 到 3 里的命令依次运行：`train_ddp.py` 写出的 `steer.pt` 是 `split_w.py` 和 `export_onnx.py` 的输入。

### 4. 数 UniAD 第一阶段权重文件里的数（可选）

保持第 2 步的虚拟环境处于激活状态：

```bash
curl -L -o uniad_base_track_map.pth https://huggingface.co/OpenDriveLab/UniAD2.0_R101_nuScenes/resolve/main/ckpts/uniad_base_track_map.pth
sha256sum uniad_base_track_map.pth
python uniad_params.py uniad_base_track_map.pth
```

预期：`sha256sum` 输出 `73cd9134feebae2ac42f6f30d651f4fc20247fee2b399bdf05d67386264907ad`，`uniad_params.py` 输出结果 5 里的那一段。[runs/2026-12-19-uniad-checkpoint/run.json](runs/2026-12-19-uniad-checkpoint/run.json) 记录了那次运行。

### 5. 重画三张图（可选）

```bash
pip install matplotlib
python make_figures.py
```

预期输出三行：`wrote images/flops-per-byte-a100-h100.png`、`wrote images/uniad-gpu-memory.png` 和 `wrote images/a100-h100-h200.png`。这三张图用 matplotlib 3.10.8 从 [evidence/summary.json](evidence/summary.json) 画出；要改数字，先改 [evidence/sources.json](evidence/sources.json) 或 `runs/` 里的输出，再运行 `python roofline.py --write-summary`，然后重画。

### 步骤出错时

| 看到的信息 | 原因 | 处理 |
|---|---|---|
| `RUN_ALL=FAIL`，每一步都是 `exit=127`，`out/01_train_one.err.txt` 里是 `python: command not found` 或 `torchrun: command not found` | 第 2 步的虚拟环境没有激活 | 运行 `. .venv/bin/activate`，再做第 3 步 |
| `FileNotFoundError: [Errno 2] No such file or directory: 'steer.pt'` | `split_w.py` 或 `export_onnx.py` 先于 `train_ddp.py` 运行 | 在同一个目录先运行 `torchrun --nproc_per_node=2 train_ddp.py` |
| `FileNotFoundError: [Errno 2] No such file or directory: 'uniad_base_track_map.pth'` | 当前目录里没有权重文件 | 在这个目录运行第 4 步的 `curl` 那一行，或者给出文件路径 |
| `ModuleNotFoundError: No module named 'matplotlib'` | 第 5 步所用的 Python 没装 matplotlib | `pip install matplotlib` |
| `sha256sum` 输出的哈希不同 | 下载不完整或文件不对 | 重新下载；文件大小是 765,335,380 字节 |
