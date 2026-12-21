# B300 上的 INT4 和 NVFP4：INT4 权重按 BF16 来乘，NVFP4 直接用 FP4 张量核指令

[![目标芯片](https://img.shields.io/badge/%E7%9B%AE%E6%A0%87%E8%8A%AF%E7%89%87-B300%20%2F%20GB300%20sm__103a%20%C2%B7%20%E5%8F%AA%E7%BC%96%E8%AF%91%E4%B8%8D%E8%BF%90%E8%A1%8C-0078D4)](#目的)
[![运行](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-%E5%8F%AA%E7%94%A8%20CPU%20%C2%B7%202026%20%E5%B9%B4%2012%20%E6%9C%88%2020%E2%80%9321%20%E6%97%A5-0078D4)](#实现效果)
[![技术栈](https://img.shields.io/badge/%E6%8A%80%E6%9C%AF%E6%A0%88-Triton%203.6.0%20%C2%B7%20ptxas%2012.9%20%C2%B7%20cuobjdump%2013.5-0078D4)](#操作步骤)
[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Qwen3--8B%20INT4%20%C3%972%20%C2%B7%20NVFP4%20%C3%972-0078D4)](#结果-3四个版本量化的是同样的-6946-亿个权重)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-14%20%E4%B8%AA%20unittest-0078D4)](#1-获取文件并运行离线测试)

作者：魏新宇 · [English](README.md) · 属于 [大模型量化方法对比与实践](../README-CN.md)

## 目的

Hugging Face 上同一个千问3-8B 有两种 4 位格式：INT4（千问官方的 `Qwen/Qwen3-8B-AWQ`、Red Hat 的 `RedHatAI/Qwen3-8B-quantized.w4a16`）和 NVFP4（`nvidia/Qwen3-8B-NVFP4`、`RedHatAI/Qwen3-8B-NVFP4`）。两种都存 4 位权重，文件也差不多大：6.10 GB 和 6.40 GB。放到 NVIDIA B300 上，两者在 GPU 里走的不是同一条路。本章手上没有 B300，用四个办法看清 B300 在两种情况下各在乘什么：在 CPU 上把同一个 Triton 矩阵乘编给 B300 的指令集，读机器码；问 NVIDIA 的汇编器 Blackwell 张量核指令认哪些输入类型；读四个 checkpoint 的文件头；再手算 32 个数。五个问题：

1. B300 的张量核指令收不收 INT4？
2. 权重是 INT4 的 kernel 编给 B300 是什么样，解包权重要多花多少？
3. 四个 checkpoint 按部件各存了什么？
4. 真实权重存成哪种 4 位误差小，差别从哪来？
5. 权重和激活都是 FP8 时，乘之前有没有反量化？

答案在[实现效果](#实现效果)，每条都链到运行文件；[放到 B300 上意味着什么](#放到-b300-上意味着什么)给出建议，其中按规格表推算的部分不是实测；[操作步骤](#操作步骤)在 CPU 上把每个程序重跑一遍，并和发布的日志逐行对照。

<img src="images/nvidia-nvfp4-two-level-scaling.gif" width="760" alt="NVIDIA 的 NVFP4 动图。每个数是 FP4 E2M1：1 位符号、2 位指数、1 位尾数。数按 16 个一块分组，每块有自己的 FP8 E4M3 比例尺（按块缩放）；整个张量上面再有一个 FP32 E8M23 比例尺（按张量缩放）。">

来源：NVIDIA，[Introducing NVFP4 for Efficient and Accurate Low-Precision Inference](https://developer.nvidia.com/blog/introducing-nvfp4-for-efficient-and-accurate-low-precision-inference/)，NVIDIA Technical Blog，2025 年 6 月 24 日，Figure 2 "NVFP4 two-level scaling per-block and per-tensor precision structure"（NVFP4 按块、按张量两级缩放的结构）；该文的动图，未作改动，2026 年 12 月 21 日读取。看什么：16 个 FP4 数共用一个 E4M3 比例尺，整个张量再共用一个 FP32 比例尺；结果 3 里 NVFP4 版存的正是这些，在 B300 上块比例尺和数一起进张量核指令（结果 1）。INT4 版存的则是 4 位整数，每 128 个权重一个 BF16 比例尺和一个零点。

```mermaid
flowchart TB
  subgraph HF["Hugging Face: the same Qwen3-8B in two 4-bit formats, file headers only"]
    direction LR
    I["INT4 checkpoints: Qwen3-8B-AWQ, RedHatAI w4a16<br/>4-bit integers, scale and zero point per 128<br/>activations stay BF16 (W4A16), 6.10 GB"]
    N["NVFP4 checkpoints: nvidia, RedHatAI<br/>FP4 E2M1, E4M3 scale per 16<br/>activations quantized to FP4 too (W4A4), 6.40 GB"]
  end
  subgraph CPU["On a CPU: Triton 3.6.0 compiles one GEMM for GB300 / B300 (sm_103a)"]
    direction LR
    W["W4A16 kernel: unpack, subtract 8, to BF16, times scale<br/>then UTCHMMA, kind::f16<br/>LOP3 1,340, PRMT 1,154"]
    M["MXFP4 kernel, tl.dot_scaled: FP4 bytes go in as they are<br/>UTCOMMA, kind::mxf4<br/>LOP3 249, PRMT 176"]
  end
  subgraph AS["ptxas-blackwell 12.9: which tcgen05.mma kinds does sm_103a accept?"]
    direction LR
    A["kind::i4<br/>Unknown modifier '.kind::i4'"]
    B["kind::mxf4nvf4, one scale per 16<br/>compiles to UTCOMMA.BLOCK16"]
  end
  I -->|"runs as"| W
  N -->|"closest Triton kernel"| M
  W -->|"no 4-bit integer kind to move to"| A
  M -->|"same instruction, NVFP4 kind"| B
```

图的意思：上面是两类 checkpoint，中间是各自需要的 kernel 和机器码里的指令条数（LOP3 是三输入逻辑运算，PRMT 是字节重排，都是解包、重排 4 位数据用的），下面是汇编器的回答，它解释了两者的差别。这是原创示意图，数字出自下面各结果链接的日志。

开始之前要知道的五件事：全部在一台没有 GPU 的机器上跑（WSL 2，Ubuntu 24.04），时间是 2026 年 12 月 20 日和 21 日，没有在 B200、B300 或任何 GPU 上运行 kernel，所以没有速度和功耗数字，精度数字出自模型卡；B300 和 GB300 同属计算能力 10.3，编译器把这个目标叫 `sm_103a`（[CUDA GPU Compute Capability](https://developer.nvidia.com/cuda-gpus)），所以标成 GB300 的机器码就是 B300 跑的那份，但两者的算力规格不同，下面分开写；指令条数是一条指令在一个 kernel 的机器码（`cuobjdump -sass`）里出现几次，不是运行时执行几次；误差是一个值和量化后再读回来的值之差的绝对值的平均；运行文件保持运行时写下的样子，注释和标签是中文，只去掉了 `out/probe_isa.log` 里 2 行的运行目录绝对路径，编出的 42 个 kernel 只保留结果 2 那四个 GB300 kernel（[`runs/published_changes.json`](runs/published_changes.json)）。

## 实现效果

五个结果：

1. [B300 的张量核指令有 FP4，没有 INT4](#结果-1b300-的张量核指令有-fp4-没有-int4)：ptxas-blackwell 12.9 对 `sm_103a`（B300）和 `sm_100a`（B200）都不认 `tcgen05.mma` 的 `kind::i4`，报 `Unknown modifier '.kind::i4'`。同一条指令换成 `kind::mxf4`（MXFP4）和 `kind::mxf4nvf4`（NVFP4，每 16 个数一个比例尺）都编得过，后者在 B300 上是 `UTCOMMA.BLOCK16`。老指令 `mma.sync` 还收 4 位整数，但在 B300 上汇编器把它拆成两次 INT8 运算。
2. [INT4 权重的 kernel 按 BF16 来乘，并多出解包指令](#结果-2int4-权重的-kernel-按-bf16-来乘并多出解包指令)：编给 GB300，W4A16 kernel 用的是 `UTCHMMA`（`kind::f16`），即 BF16 张量核那条路，LOP3 1,340 条、PRMT 1,154 条，纯 BF16 kernel 是 581 条和 448 条。MXFP4 kernel 把 FP4 直接交给 `UTCOMMA`，只有 249 条和 176 条。
3. [四个版本量化的是同样的 69.46 亿个权重](#结果-3四个版本量化的是同样的-6946-亿个权重)：INT4 加 0.136 GB 比例尺和零点（平均每个权重 4.156 位），激活保持 16 位；NVFP4 加 0.434 GB 比例尺（4.5 位），激活也量化成 4 位。四个版本的 embedding 和 lm_head 都是 BF16，占 INT4 文件的 41%、NVFP4 文件的 39%。
4. [误差差距主要来自分组大小，不是整数还是浮点](#结果-4误差差距主要来自分组大小不是整数还是浮点)：真实权重上，每 128 个一个比例尺的 INT4 误差是 NVFP4 的 1.26 到 1.47 倍；每 16 个一个 E4M3 比例尺的 INT4 是 1.04 倍。32 个激活里有一个离群值时，整行一个 INT4 比例尺把其余 31 个都存成 0；NVFP4 每 16 个一组，只丢 15 个。
5. [FP8 把比例尺放在乘完以后，结果一样](#结果-5fp8-把比例尺放在乘完以后结果一样)：32 个 FP8 乘积在 FP32 里累加（67,600），再乘一次比例尺得 3.9155，和先把 64 个数都反量化再乘一样；准确答案是 3.8848。每 16 个一个比例尺时，两种顺序都得 3.8747。vLLM 分块 FP8 的 Triton kernel 也是在每次 `tl.dot` 之后乘比例尺。

数据来源：全部出自一次运行 [`runs/2026-12-20_cpu/`](runs/2026-12-20_cpu/)。结果 1、2 出自 [`out/probe_tcgen05_fp4.log`](runs/2026-12-20_cpu/out/probe_tcgen05_fp4.log)、[`out/probe_tcgen05_i8.log`](runs/2026-12-20_cpu/out/probe_tcgen05_i8.log)、[`out/probe_mma_types.log`](runs/2026-12-20_cpu/out/probe_mma_types.log) 和 [`out/probe_isa.log`](runs/2026-12-20_cpu/out/probe_isa.log)，四个 GB300 kernel 的机器码在 [`out/isa/`](runs/2026-12-20_cpu/out/isa/)；结果 3 出自 [`out/model_parts.log`](runs/2026-12-20_cpu/out/model_parts.log)；结果 4 出自 [`out/real_weights_4bit.log`](runs/2026-12-20_cpu/out/real_weights_4bit.log) 和 [`out/quant32.log`](runs/2026-12-20_cpu/out/quant32.log)；结果 5 出自 [`out/fp8_example.log`](runs/2026-12-20_cpu/out/fp8_example.log)、[`out/int8_vs_fp8.log`](runs/2026-12-20_cpu/out/int8_vs_fp8.log)、[`out/read_headers.log`](runs/2026-12-20_cpu/out/read_headers.log) 和 [`out/vllm_block_fp8.log`](runs/2026-12-20_cpu/out/vllm_block_fp8.log)。[`runs/make_summary.py`](runs/make_summary.py) 把下面的每个数汇总进 [`runs/summary.json`](runs/summary.json)，[`images/make_charts.py`](images/make_charts.py) 用它画两张图。引用的网页连同网址、读取时间和 SHA-256 列在 [`runs/sources.json`](runs/sources.json)。

<img src="images/gb300-isa-en.png" width="900" alt="分组柱状图：同一个 Triton 矩阵乘按四种输入类型编给 GB300（sm_103a，即 B300 的指令集），统计机器码里 LOP3 和 PRMT 指令的条数。BF16 × BF16，UTCHMMA kind::f16：LOP3 581、PRMT 448。FP8 × FP8，UTCQMMA kind::f8f6f4：558 和 448。BF16 × INT4 权重，UTCHMMA kind::f16：1,340 和 1,154，标注 INT4 权重解包后按 BF16 乘，比 BF16 kernel 多 759 条 LOP3、706 条 PRMT。MXFP4 × MXFP4，UTCOMMA kind::mxf4：249 和 176。脚注：Triton 3.6.0，128 × 128 × 128 分块，4 个 warp，机器码用 cuobjdump 13.5 读取；在 CPU 上编译，没有运行。">

图的意思：INT4 权重的 kernel（第三组柱子）的 LOP3、PRMT 指令是 BF16 kernel 的两倍多，乘法仍走 BF16 那条路（`UTCHMMA`）；MXFP4 kernel 把 4 位数据和比例尺直接交给 `UTCOMMA`，这两类指令最少。这些是机器码里的条数，不是运行时执行的次数。

### 结果 1：B300 的张量核指令有 FP4 没有 INT4

Blackwell 的张量核指令是 `tcgen05.mma`，它的 `kind` 字段规定输入类型。[`probe_tcgen05_fp4.py`](runs/2026-12-20_cpu/probe_tcgen05_fp4.py) 拿 Triton 为 GB300 MXFP4 kernel 写出的 PTX，只改 kind 和比例尺向量（INT4 拿 FP8 kernel 的 PTX），交给 ptxas-blackwell 12.9 分别编给 `sm_100a`（B200）和 `sm_103a`（B300）。[`probe_tcgen05_i8.py`](runs/2026-12-20_cpu/probe_tcgen05_i8.py) 对 INT8 做同样的事：

| PTX 里 `tcgen05.mma` 的 kind | 输入类型 | B200（`sm_100a`） | B300（`sm_103a`） |
|---|---|---|---|
| `kind::mxf4` | MXFP4：FP4 E2M1，每 32 个一个 E8M0 比例尺 | 编译通过：`UTCOMMA` ×2 | 编译通过：`UTCOMMA` ×2 |
| `kind::mxf4nvf4`，`scale_vec::4X` | NVFP4：FP4 E2M1，每 16 个一个 E4M3 比例尺 | 编译通过：`UTCOMMA.4X` ×2 | 编译通过：`UTCOMMA.BLOCK16` ×2 |
| `kind::i4` | INT4 | `Unknown modifier '.kind::i4'` | `Unknown modifier '.kind::i4'` |
| `kind::f8f6f4` | FP8、FP6、FP4 | 编译通过 | 编译通过 |
| `kind::i8` | INT8 | 编译通过 | `Feature '.kind::i8' not supported on .target 'sm_103a'` |

NVFP4 的比例尺是指令的一部分：B300 上一条 `UTCOMMA.BLOCK16` 同时接收 4 位数据和每 16 个一个的比例尺。INT4 在两种芯片上都根本没有对应的 kind。较老的 warp 级指令 `mma.sync` 还接收 4 位整数，[`probe_mma_types.py`](runs/2026-12-20_cpu/probe_mma_types.py) 每种类型手写一条指令来查：只有 A100 有原生的 INT4 运算（`IMMA.16864.S4.S4`）；编给 H100、B200 和 GB300 时，汇编器把一条 INT4 的 `mma.sync` 拆成两次 INT8 运算（`IMMA.16832.S8.S8` ×2，[`out/probe_mma_types.log`](runs/2026-12-20_cpu/out/probe_mma_types.log)）。INT8 在 B200 上有 kind、在 B300 上没有，和 NVIDIA 的规格一致：8 块 GPU 的 HGX B200 列 INT8 72 POPS、FP8/FP6 72 PFLOPS，HGX B300 是 3 POPS 对 72 PFLOPS，差 24 倍（[NVIDIA HGX](https://www.nvidia.com/en-us/data-center/hgx/)；"Specification in Sparse. Dense is ½ sparse spec shown."，即按带稀疏写，不带稀疏是一半）；72 块 GPU 的 GB300 NVL72 整柜是 24 POPS 对 720 PFLOPS，差 30 倍（[NVIDIA GB300 NVL72](https://www.nvidia.com/en-us/data-center/gb300-nvl72/)；"All Tensor Core specifications are with sparsity unless otherwise noted."，即张量核数字除非另注都带稀疏）。边界：只问了汇编器认不认指令；改过的 kernel 没有运行，比例尺的排法也没有跟着新 kind 调整。

### 结果 2：INT4 权重的 kernel 按 BF16 来乘并多出解包指令

[`kernels.py`](runs/2026-12-20_cpu/kernels.py) 里是同一个分块矩阵乘 C = A × B 的六种输入类型，[`probe_isa.py`](runs/2026-12-20_cpu/probe_isa.py) 把每种编给六种芯片。W4A16 kernel `mm_w4a16` 的循环，第 55 到 65 行，去掉了注释：

```python
for k0 in range(0, K, BK):
    rk = k0 + tl.arange(0, BK)
    a = tl.load(a_ptr + rm[:, None] * K + rk[None, :], mask=rm[:, None] < M, other=0.0)
    rp = k0 // 2 + tl.arange(0, BK // 2)
    p = tl.load(b_ptr + rp[:, None] * N + rn[None, :])
    lo = (p & 0xF).to(tl.int8) - 8
    hi = (p >> 4).to(tl.int8) - 8
    b = tl.join(lo, hi).permute(0, 2, 1).reshape(BK, BN)
    s = tl.load(s_ptr + (k0 // BK) * N + rn)
    b = b.to(tl.bfloat16) * s[None, :]
    acc = tl.dot(a, b, acc)
```

激活 `a` 按 BF16 读进来，不动。权重一个字节装两个 4 位数：kernel 取出低 4 位和高 4 位，减 8（范围 −8 到 7），按 K 方向排回去，转成 BF16，再乘这一组的比例尺。这就是反量化；然后 `tl.dot` 算的是 BF16 乘 BF16。按 128 × 128 × 128 分块、4 个 warp、3 级流水编给 GB300：

| `kernels.py` 里的 kernel | 进张量核的是什么 | 机器码里的矩阵乘指令 | PTX 指令的 kind | LOP3 指令条数 | PRMT 指令条数 |
|---|---|---|---|---|---|
| `mm_bf16` | BF16 × BF16 | `UTCHMMA` ×16 | `kind::f16` | 581 | 448 |
| `mm_fp8` | FP8 E4M3 × FP8 E4M3 | `UTCQMMA` ×8 | `kind::f8f6f4` | 558 | 448 |
| `mm_w4a16` | BF16 激活 × 换成 BF16 的 INT4 权重 | `UTCHMMA` ×16 | `kind::f16` | 1,340 | 1,154 |
| `mm_w8a16` | BF16 激活 × 换成 BF16 的 INT8 权重 | `UTCHMMA` ×16 | `kind::f16` | 961 | 896 |
| `mm_mxfp4` | MXFP4 × MXFP4，带各自的比例尺 | `UTCOMMA` ×2 | `kind::mxf4.block_scale` | 249 | 176 |
| `mm_int8` | INT8 × INT8 | `IMMA.16832.S8.S8.SAT` ×128 | 没有：`mma.sync`，较老的 warp 级指令 | 597 | 384 |

W4A16 kernel 比 BF16 kernel 多 759 条 LOP3、706 条 PRMT，乘法走的仍是 BF16 张量核。这一点在哪块 GPU 上都一样：W4A16 版的激活是 BF16，权重必须先变成 BF16 才能乘。B300 缺的是一条 4 位的出路：`tcgen05.mma` 没有 INT4 的 kind（结果 1），就算把激活也量化成 INT4，整数版本也没有 4 位的张量核可用，而 NVFP4 有。MXFP4 kernel 的这两类指令比 BF16 kernel 还少，因为 4 位数据和比例尺原样进指令。Triton 3.6 把 INT8 kernel 编给 B200 和 GB300 时用的是较老的 `mma.sync`（`IMMA`），不是 `tcgen05`；在 GB300 上本来也没有 `tcgen05` 的 INT8 kind 可用（结果 1）。同样几个 kernel 编给 A100、H100、B200、MI300X、MI355X 的结果在 `out/probe_isa.log`；H100 上 MXFP4 kernel 也是按 BF16 乘（`HGMMA.64x128x16.F32.BF16`），因为 Hopper 没有 FP4 张量核指令。边界：这些是代码里的条数，不是执行次数；解包在 B300 上要多花多少时间，没有测。

### 结果 3：四个版本量化的是同样的 69.46 亿个权重

[`model_parts.py`](runs/2026-12-20_cpu/model_parts.py) 只读四个 checkpoint 的配置和 safetensors 文件头，不下载权重，按部件把张量字节加起来：

| checkpoint 的部件 | INT4：`Qwen/Qwen3-8B-AWQ`、`RedHatAI/Qwen3-8B-quantized.w4a16` | NVFP4：`nvidia/Qwen3-8B-NVFP4`、`RedHatAI/Qwen3-8B-NVFP4` |
|---|---|---|
| 线性层权重（注意力投影 0.755 GB，MLP 2.718 GB） | 69.46 亿个 4 位整数，一个 I32 装 8 个 | 69.46 亿个 FP4 E2M1，一个 U8 装 2 个 |
| 权重的比例尺和零点 | 每 128 个权重一个 BF16 比例尺加一个 4 位零点：0.136 GB，平均每个权重 4.156 位 | 每 16 个权重一个 E4M3 比例尺，每个矩阵再加一个 FP32：0.434 GB，平均每个权重 4.5 位 |
| 线性层的输入（激活） | 不量化：AWQ 没有存激活比例尺，Red Hat 的配置不量化激活（W4A16） | 量化成 4 位：NVIDIA 每个线性层存一个 FP32 输入比例尺，Red Hat 的配置写 float 4 位、每 16 个一组、dynamic（W4A4） |
| KV cache | 千问没写；Red Hat 的 `kv_cache_scheme` 是 None | NVIDIA 是 FP8，每层一个 key 比例尺、一个 value 比例尺；Red Hat 的 `kv_cache_scheme` 是 None |
| embedding、lm_head、norm | BF16：1.245 + 1.245 + 0.001 GB，占文件 41% | BF16，字节相同，占文件 39% |
| 整个文件 | 6.10 GB | 6.40 GB |

同一种格式的两个版本，每个部件的字节都相同，所以差别来自格式本身，不是谁做的量化。NVFP4 在比例尺上多花 0.298 GB，换来 4 位的激活，可以进 FP4 张量核。边界：字节数是文件头里的张量字节；这几个版本的精度没有在这里测（模型卡的数见[放到 B300 上意味着什么](#放到-b300-上意味着什么)）。

### 结果 4：误差差距主要来自分组大小，不是整数还是浮点

<img src="images/nvidia-nvfp4-vs-mxfp4-blocks.gif" width="760" alt="NVIDIA 的分块结构对比动图。MXFP4：每块 32 个数，每块一个 2 的幂次比例尺，标注较粗。NVFP4：每块 16 个数，每块一个动态比例尺，标注较细；放大的一块写着 x = x_q × s，即微块缩放。">

来源：NVIDIA，[Introducing NVFP4 for Efficient and Accurate Low-Precision Inference](https://developer.nvidia.com/blog/introducing-nvfp4-for-efficient-and-accurate-low-precision-inference/) 的 Figure 5 "NVFP4 enables finer-grained quantization compared to MXFP4 with micro-block scaling"（NVFP4 用微块缩放，量化粒度比 MXFP4 细）；该文的动图，未作改动。看什么：MXFP4 是 32 个数共用一个 2 的幂次比例尺，NVFP4 是 16 个数共用一个 E4M3 比例尺。原文："By reducing the group size from 32 elements to 16 values per block, NVFP4 enables finer-grained scaling than MXFP4."（把每组从 32 个减到 16 个，NVFP4 的缩放比 MXFP4 细。）下表在真实权重上量出分组大小和比例尺类型对误差的影响，并把 INT4 放进同样的分组里比较。

[`real_weights_4bit.py`](runs/2026-12-20_cpu/real_weights_4bit.py) 从 Hugging Face 读 `Qwen/Qwen2.5-7B-Instruct` 第 0 层三个矩阵各前 8 行的 BF16 原始字节，直接四舍五入存成五种 4 位：

| 4 位存法（直接四舍五入，没有校准） | 平均每个权重几位 | 误差是 NVFP4 的几倍：`self_attn.q_proj` [3584, 3584] | 误差是 NVFP4 的几倍：`mlp.gate_proj` [18944, 3584] | 误差是 NVFP4 的几倍：`mlp.down_proj` [3584, 18944] | 误差是 NVFP4 的几倍：三个平均 |
|---|---|---|---|---|---|
| INT4，每 128 个一个 BF16 比例尺，对称 | 4.125 | 1.45 | 1.47 | 1.50 | 1.47 |
| INT4，每 128 个一个 BF16 比例尺加零点（AWQ 的存法） | 4.156 | 1.22 | 1.26 | 1.30 | 1.26 |
| MXFP4，每 32 个一个 E8M0 比例尺 | 4.25 | 1.20 | 1.21 | 1.25 | 1.22 |
| INT4，每 16 个一个 E4M3 比例尺 | 4.5 | 1.02 | 1.03 | 1.08 | 1.04 |
| NVFP4，每 16 个一个 E4M3 比例尺，每个矩阵再一个 FP32 | 4.5 | 1.00 | 1.00 | 1.00 | 1.00 |

<img src="images/error-en.png" width="900" alt="横向柱状图：千问2.5-7B-Instruct 第 0 层真实权重存成五种 4 位的平均绝对误差，以 NVFP4 = 1.00 为基准，越短越好：INT4 每 128 个一个 BF16 比例尺、对称，1.47，每个权重 4.125 位；INT4 每 128 个一个 BF16 比例尺加零点（AWQ 的存法），1.26，4.156 位；MXFP4 每 32 个一个 E8M0 比例尺，1.22，4.25 位；INT4 每 16 个一个 E4M3 比例尺，1.04，4.5 位；NVFP4 每 16 个一个 E4M3 比例尺、每个矩阵再一个 FP32，1.00，4.5 位。">

INT4 按 NVFP4 的方式分组（16 个一组、E4M3 比例尺）后，平均误差只比 NVFP4 高 4%，所以差距主要来自分组大小，不是整数还是浮点。整数的刻度是均匀的（−8 到 7）；FP4 只有 0、0.5、1、1.5、2、3、4、6 和它们的负数，靠近 0 密。激活更难，难在离群值。同一个程序里，32 个激活中有一个离群值 60，其余 31 个的绝对值都不超过 2.12：整行一个 INT4 比例尺，其余 31 个全被存成 0（平均误差 0.8524）；NVFP4 每 16 个一组，只有和离群值同组的 15 个被存成 0（平均误差 0.4133）。[`quant32.py`](runs/2026-12-20_cpu/quant32.py) 在权重上看到的是同一回事：一行 32 个权重里有一个大数、每 32 个一个比例尺时，它打印出来的 8 个小权重 INT4 全部存成 0，MXFP4 有 6 个存成 0，NVFP4 一个都没有。边界：只有一个模型的 24 行；AWQ、GPTQ 会拿数据校准、降低 INT4 的误差，这里没有测。

### 结果 5：FP8 把比例尺放在乘完以后，结果一样

千问官方的 FP8 版 `Qwen/Qwen3-8B-FP8` 的配置写着 `weight_block_size` [128, 128]、`activation_scheme` dynamic（[`out/read_headers.log`](runs/2026-12-20_cpu/out/read_headers.log)）。B300 能直接乘 FP8（`UTCQMMA`，结果 2），所以唯一的问题是比例尺放在哪。[`fp8_example.py`](runs/2026-12-20_cpu/fp8_example.py) 把 32 个激活（1、2、3、4 重复 8 遍）和 `quant32.py` 的 32 个权重存成 FP8 E4M3，用两种顺序算 y = Σ x·w；准确答案是 3.8848：

| 比例尺 | FP8 乘积在 FP32 里累加 | 乘完再乘比例尺 | 先把 64 个数都反量化再乘 | 和 3.8848 的误差 |
|---|---|---|---|---|
| 整个张量一个：激活 0.008929，权重 0.006487 | 67,600 | 3.9155 | 3.9155 | 0.79% |
| 每 16 个一个 | 63,776 和 60,288 | 3.8747 | 3.8747 | 0.26% |

两种顺序结果相同，因为同一组里比例尺是常数，可以提到求和外面：Σ (sx·qx)(sw·qw) = sx·sw·Σ qx·qw。整个张量一个比例尺时的误差来自 FP8 的刻度：FP8 E4M3 在 256 到 448 之间只有 7 个值，每格 32（[`out/int8_vs_fp8.log`](runs/2026-12-20_cpu/out/int8_vs_fp8.log)），所以激活 3 除以比例尺是 336，只能存成 320。vLLM 分块 FP8 的 Triton kernel 也是这么做的；[`vllm_block_fp8.py`](runs/2026-12-20_cpu/vllm_block_fp8.py) 打印出提交 `08628f8` 里 `fp8_utils.py` 的第 945 行：

```python
accumulator += tl.dot(a, b) * a_s[:, None] * b_s[None, :]
```

K 方向的块大小是 `block_size[1]`（第 1100 行），A 是激活、每个 token 组一个比例尺，B 是权重、每块一个比例尺（第 1017 到 1020 行）。所以反量化是两件事：换类型、乘比例尺。三种格式都要乘比例尺；只有 INT4 版的权重还要换类型，因为它的激活是 BF16，而 B300 没有可以乘的 4 位整数 kind。边界：32 个数的例子是在 CPU 上用 FP32 算的（两个 FP8 数的乘积在 FP32 里是精确的）；只读了 vLLM 的 Triton 实现，vLLM 在 B300 上实际选哪个 FP8 kernel 没有测。

## 放到 B300 上意味着什么

这一节是按规格表、结果 3 的文件字节和 vLLM、TensorRT-LLM 的文档推算的，都不是实测。

<img src="images/nvidia-fp4-performance-by-gpu.webp" width="760" alt="NVIDIA 的柱状图 Evolution of Performance Across GPU Generations：各代 GPU 在所支持的最低精度浮点类型上的算力，单位是每块 GPU 的 PFLOPS，分不带稀疏和带稀疏。A100（FP16）0.3 和 0.6，H100（FP8）1.9 和 3.9，B200（FP4）9 和 18，B300（FP4）13 和 18，GB200（FP4）10 和 20，GB300（FP4）15 和 20；一个箭头标出从 H100 带稀疏到最高的 5x。">

来源：NVIDIA，[Introducing NVFP4 for Efficient and Accurate Low-Precision Inference](https://developer.nvidia.com/blog/introducing-nvfp4-for-efficient-and-accurate-low-precision-inference/) 的 Figure 1 "Peak low-precision performance across NVIDIA GPU architectures"（各代 GPU 的低精度峰值算力）；该文的图，未作改动。看什么：B300 和 GB300 是两根不同的柱子。每块 GPU 的 FP4，B300 不带稀疏 13、带稀疏 18 PFLOPS，GB300 是 15 和 20。HGX 页面给 8 块 GPU 的 HGX B300 写的不带稀疏 FP4 是 108 PFLOPS，每块 13.5；下表的算力都按 HGX 和 GB300 NVL72 两个页面算。

| 对比项 | INT4 版 | FP8 版 | NVFP4 版 |
|---|---|---|---|
| 权重进张量核之前 | 换成 BF16（反量化） | 不动：就是 FP8 | 不动：就是 FP4 |
| 激活进张量核之前 | 本来就是 BF16 | 运行时量化成 FP8 | 运行时量化成 FP4 |
| 比例尺在哪一步乘 | 乘之前，乘在每个权重上 | 乘之后，乘在 FP32 结果上 | 指令里，每 16 个一个 |
| B300、GB300（`sm_103a`）的矩阵乘指令 | `UTCHMMA` | `UTCQMMA` | `UTCOMMA.BLOCK16` |
| B300 每块 GPU 的张量核算力，规格，带稀疏（HGX B300 ÷ 8） | 4.5 PFLOPS（BF16 这一档） | 9 PFLOPS | 18 PFLOPS |
| GB300 每块 GPU 的张量核算力，规格，带稀疏（GB300 NVL72 ÷ 72） | 5 PFLOPS（BF16 这一档） | 10 PFLOPS | 20 PFLOPS |

- **算力。** [HGX 页面](https://www.nvidia.com/en-us/data-center/hgx/)列出 8 块 GPU 的 HGX B300，带稀疏：FP4 144 PFLOPS（不带稀疏 108），FP8/FP6 72 PFLOPS，FP16/BF16 36 PFLOPS，INT8 3 POPS；除以 8，每块 GPU 是 18、9、4.5 PFLOPS（FP4 不带稀疏 13.5）。GB300 NVL72 页面列出 72 块 GPU 整柜：FP4 1,440 PFLOPS（不带稀疏 1,080），FP8/FP6 720 PFLOPS，FP16/BF16 360 PFLOPS，INT8 24 POPS，每块 GPU 是 20、10、5 PFLOPS（FP4 不带稀疏 15）。两种机器上 INT4 版都走 BF16 这一档，NVFP4 版走 FP4 这一档，纸面上差 4 倍。这在张量核是瓶颈的地方起作用，比如长提示词的 prefill；实际差距会小一些，因为注意力、norm 和激活的量化不在 FP4 张量核上算。
- **显存。** batch 为 1 时，每生成一个 token 要把线性层权重、它们的比例尺和 lm_head 各读一遍（embedding 只读一行）：INT4 版 4.854 GB，NVFP4 版 5.152 GB，多 6.1%。在显存带宽是瓶颈的地方，比如小 batch 的 decode，INT4 最多能快这么多；两版相同的 KV cache 读取会把这个差距再摊薄。
- **推理引擎。** checkpoint 声明的不一定就是实际跑的；推理引擎加载模型时挑 kernel。vLLM："Marlin always runs with 16-bit activations."（Marlin 的激活固定是 16 位），所以 INT4 的 AWQ、GPTQ 按 W4A16 跑。NVFP4："On GPUs without a supported native FP4 GEMM kernel, vLLM falls back to weight-only (W4A16) execution via Marlin and logs a warning"（GPU 没有受支持的原生 FP4 GEMM kernel 时，vLLM 退回用 Marlin 按只量化权重的 W4A16 跑，并打一条警告）；`VLLM_STRICT_QUANT_SCHEME=1` 禁止这类回退（[Quantization](https://docs.vllm.ai/en/latest/features/quantization/)、[NVIDIA Model Optimizer](https://docs.vllm.ai/en/latest/features/quantization/modelopt/)）。INT4 权重配 8 位激活（W4A8）时，TensorRT-LLM 写明 "INT4 AWQ and GPTQ with FP8 activations require SM >= 89."（INT4 AWQ、GPTQ 配 FP8 激活要求 SM 8.9 以上）（[Support Matrix](https://nvidia.github.io/TensorRT-LLM/reference/support-matrix.html)）；在 B300 上这 8 位激活应该用 FP8，因为那里 INT8 只有 FP8 的 1/24（GB300 上是 1/30）。
- **同一个 FP8 版放到 A100 上。** vLLM："Turing/Ampere GPUs are supported for W8A16 (weight-only FP8) utilizing Marlin kernels."（Turing、Ampere 用 Marlin kernel 按只量化权重的 W8A16 跑 FP8）（[FP8 W8A8](https://docs.vllm.ai/en/latest/features/quantization/llm_compressor/fp8/)）。这时 FP8 权重在乘之前要换成 16 位：要不要反量化，由格式和 GPU 一起决定。
- **精度，来自模型卡。** Red Hat 给出相对千问3-8B 的恢复率。w4a16：AIME 2024 99.5%，AIME 2025 95.1%，GPQA diamond 94.8%。NVFP4：AIME24 81.82%，AIME25 94.74%，GPQA Diamond 91.51%（[w4a16 模型卡](https://huggingface.co/RedHatAI/Qwen3-8B-quantized.w4a16)、[NVFP4 模型卡](https://huggingface.co/RedHatAI/Qwen3-8B-NVFP4)）。两张卡给原模型打的分不一样（AIME 2024：74.58 和 75.86），所以每个版本只能和自己那张卡上的原模型比。

建议：在 B300 上先用 NVFP4 版，用 `VLLM_STRICT_QUANT_SCHEME=1` 启动服务，免得它不声不响退回 W4A16，再在自己的评测集上验精度。只有验出来掉分不能接受时才换回 INT4，并且只指望 INT4 省显存，不指望它省算力。理由：INT4 版在 B300 上走 BF16 的路，也没有 4 位整数的 kind 可换（结果 1、2）；纸面上 FP4 是 BF16 的 4 倍算力，而 INT4 每个 token 只少读 6.1% 的字节；模型卡上有一个 NVFP4 版的 AIME24 恢复率只有 81.82%，掉得够多，公开数字代替不了自己的测试。

## 操作步骤

每个程序都在 CPU 上运行。第 1 步只要 Python；第 2 到 4 步要 x86-64 的 Linux、Python 3.12，以及能访问 pypi.org、download.pytorch.org、huggingface.co 和 raw.githubusercontent.com 的网络。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约耗时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取文件，运行离线测试 | `git clone`、`python3 -m unittest discover -s tests -v` | 不到 1 分钟 |
| 2 | x86-64 的 Linux | 建一个装好本次运行所用包的 Python 环境 | `python3 -m venv`、`pip install` | 约 1 分钟 |
| 3 | 同一台机器 | 在空目录里重跑十一个程序，和发布的文件对照 | `bash runs/rerun.sh` | 约 2 分钟，大部分在编译 |
| 4 | 同一台机器，可选 | 重画两张图 | `python images/make_charts.py` | 不到 1 分钟 |

耗时来自 2026 年 12 月 21 日在新环境里把这几步重跑一遍。

前提条件：

- **第 1 步。** 带标准库的 Python 3；不需要 GPU，克隆之后不需要联网。
- **第 2 到 4 步。** x86-64 的 Linux，带 `python3-venv` 的 Python 3.12；本次用的是 WSL 2 上的 Ubuntu 24.04，16 核，Python 3.12.3。不需要 GPU，也不需要 CUDA 工具包：汇编器（来自 CUDA 12.9 的 ptxas-blackwell，用于 `sm_100a` 和 `sm_103a`）随 Triton 一起装，反汇编器 `cuobjdump`、`nvdisasm` 在 `nvidia-cuda-cuobjdump`、`nvidia-cuda-nvdisasm` 两个 wheel 里，因为 Triton 3.6 自带的反汇编器读不了 `sm_103a`。

### 1. 获取文件并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Quantization-Methods-Comparison-and-Practice/INT4-vs-NVFP4-on-B300
cd Deep-Learning/Quantization-Methods-Comparison-and-Practice/INT4-vs-NVFP4-on-B300
python3 runs/make_summary.py --check
python3 -m unittest discover -s tests -v
```

核对和测试最后输出：

```text
SUMMARY_UP_TO_DATE
...
Ran 14 tests in <n>s

OK
```

测试核对：每个运行文件的 SHA-256；每个日志都以 `exit=0` 结尾；`runs/summary.json` 和日志算出来的一致；结果 1、2、3、5 的结论对得上日志和机器码文件；规格表的算术；引用的原文都在 `runs/sources.json` 里；中英 README 里的关键数字；所有相对链接；`images/SOURCES.json` 里 NVIDIA 原图的 SHA-256。

### 2. 建 Python 环境

```bash
python3 -m venv ~/venvs/b300
~/venvs/b300/bin/pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cpu
~/venvs/b300/bin/pip install triton==3.6.0 numpy==2.2.6 nvidia-cuda-cuobjdump==13.5.76 nvidia-cuda-nvdisasm==13.5.76
~/venvs/b300/bin/python -c "import torch, triton; print(torch.__version__, triton.__version__)"
```

最后一条命令打印：

```text
2.11.0+cpu 3.6.0
```

### 3. 重跑程序并对照

```bash
bash runs/rerun.sh ~/venvs/b300/bin/python
```

[`runs/rerun.sh`](runs/rerun.sh) 把十一个程序拷进 `/tmp` 下一个新目录，按顺序运行（`probe_isa.py` 把 7 个 kernel 编给 6 种芯片并写出 `out/isa/`，两个 `probe_tcgen05` 程序要读它；最后四个要联网），按发布日志的格式写下每个程序的输出并逐行对照，再把四个 GB300 kernel 的机器码和 PTX 逐字节对照。对照之前先去掉临时目录名，并关掉 Python 的警告，因为发布的日志里没有警告；开着警告时，`probe_isa.py` 还会打印 Triton 的一条警告：`fp8e4b8` 是 AMD gfx942 专用的，在 gfx950 上会升成 FP16，也就是日志里 MI355X 那一行。最后输出：

```text
SAME out/isa/GB300_W4A16(INT4).txt
outputs in /tmp/b300_rerun_<xxxx>
RERUN=PASS 19/19
```

### 4. 重画两张图（可选）

```bash
~/venvs/b300/bin/pip install matplotlib==3.11.1
~/venvs/b300/bin/python images/make_charts.py
```

它打印 `CHARTS_WRITTEN gb300-isa-en.png error-en.png`，用 `runs/summary.json` 画两张图。在 Linux 上重画的两张图和发布的文件（在 Windows 上画的）像素完全相同，PNG 的字节不同。

### 某一步停下来时

| 看到 | 处理 |
|---|---|
| 第 1 步出现 `SUMMARY_STALE` | 某个日志或 `runs/sources.json` 和发布的不一样：用 `git status` 查，用 `git checkout -- <文件>` 恢复 |
| 第 3 步出现 `ModuleNotFoundError: No module named 'nvidia.cu13'` | 把 `nvidia-cuda-cuobjdump==13.5.76` 和 `nvidia-cuda-nvdisasm==13.5.76` 装进同一个环境（第 2 步） |
| `DIFF probe_isa`，指令条数不同 | 换了 Triton 版本，编出来就不一样：确认第 2 步第二条命令把 `triton==3.6.0` 装进了传给 `rerun.sh` 的那个环境 |
| `DIFF model_parts`、`DIFF read_headers` 或 `DIFF real_weights_4bit` | 2026 年 12 月 20 日之后 Hugging Face 上的仓库改过，或者没连上：`DIFF` 下面几行显示差在哪；在输出目录里单独运行这个程序看报错 |
| `urllib.error.HTTPError: HTTP Error 429` | Hugging Face 限流：等几分钟再跑第 3 步 |
