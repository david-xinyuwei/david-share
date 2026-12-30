# Azure MI300X 上一次 FP8 矩阵乘跑的是哪个 kernel：aiter 按形状挑选，从单次调用测到整模型

[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Azure%20ND96isr%20MI300X%20v5%20%C2%B7%201%20%E5%9D%97%20GPU-0078D4)](#目的)
[![运行](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-2%20%E6%AC%A1%20%C2%B7%202026%20%E5%B9%B4%2012%20%E6%9C%88%2014%20%E6%97%A5-0078D4)](#实现效果)
[![技术栈](https://img.shields.io/badge/%E6%8A%80%E6%9C%AF%E6%A0%88-ROCm%207.2%20%C2%B7%20aiter%2009497204%20%C2%B7%20SGLang%2091375a40-0078D4)](#操作步骤)

作者：魏新宇 · [English](README.md) · 属于 [GPU Kernel 技术栈与工具链](../README-CN.md)

其他平台：[视频号「大魏聊科技」](../../../README.md#video-explainers-in-chinese-视频号)《MI300X矩阵乘按形状选kernel实测》 · [公众号文章](https://mp.weixin.qq.com/s/D_6jyf-sb_j2NdI4nnhspQ) · [LinkedIn 帖子](https://www.linkedin.com/feed/update/urn:li:share:7538808884795203584/)（英文）

## 目的

在 AMD Instinct MI300X 上跑块缩放 FP8 模型时，每个线性层都是一次块缩放 FP8 矩阵乘。AMD 的算子库 aiter 给每次矩阵乘挑 kernel 的办法，是拿形状 (M, N, K) 去调好的表里查。表里没有这块 GPU 的行，aiter 就对所有形状都用同一个默认 kernel。本章在一台 Azure MI300X 上实测三件事：默认 kernel 吃了多少亏，aiter 自带的调优器能追回多少，这份收益放进 SGLang 跑的整模型里还在不在。

贯穿全章的例子是 `y = x · Wᵀ`，`N = 4,096`、`K = 2,048`，正是 Qwen3-1.7B 一层里合并后的 QKV 投影。输入是 FP8：`W` 每 128 × 128 一块共用一个 scale，`x` 每行每 128 个数共用一个 scale；输出是 BF16。`W` 全是 1，`x` 每行第 `b` 段 128 个数都是 `b + 1`，所以每个输出都是 `128 × (1 + 2 + … + 16) = 17,408`。`M` 是一批里的 token 数，取 1、1,024、4,096、16,384。六个问题：

1. 没有调好的表时跑的是哪个 kernel，算得对不对？见[结果 1](#结果-1没有调好的表时四个-m-都用同一个默认-ck-kernel)。
2. aiter 的调优器试了哪些 kernel、谁赢、花多久？见[结果 2](#结果-2调优器每个形状试-135-个-kernel选出四个不同的赢家)。
3. 用上调好的表，矩阵乘快多少？见[结果 3](#结果-3用调好的表矩阵乘快-121-到-161-倍)。
4. 换一种计时方法，赢家会不会变？见[结果 4](#结果-4m--1-时计时方法决定谁赢)。
5. 同一个乘法用别的方式跑，差多少？见[结果 5](#结果-5ck-对比-sglang-的-triton-kernelpytorchtorchcompile-和-bf16)。
6. 放进整模型，收益还在不在？见[结果 6](#结果-6qwen3-17b-fp8-整模型里表让-decode-快-156-倍prefill-慢-14)。

答案在[实现效果](#实现效果)里，每条都链接到运行文件；[操作步骤](#操作步骤)教你核对文件，并在 MI300X 虚拟机上重跑两次运行。

```mermaid
flowchart LR
  subgraph VM["Azure Standard_ND96isr_MI300X_v5 Spot VM, West US: GPU 0 of 8"]
    subgraph CT["container lmsysorg/sglang-rocm:v1.0.0-rocm724-mi30x-20261213"]
      EX["our scripts: example_17408.py, ab_graph.py,<br/>timing_methods.py, torch_paths.py"] --> OP["aiter entry<br/>gemm_a8w8_blockscale_bpreshuffle"]
      SG["SGLang server<br/>Qwen3-1.7B-FP8"] --> OP
      TU["aiter tuner<br/>gemm_a8w8_blockscale_tune.py"] -->|writes| TB[("tuned table<br/>tuned_all.csv")]
      TB --> LK{"row for gfx942,<br/>304 CUs, M, N, K?"}
      OP --> LK
      LK -->|no| DEF["default CK 64×64×128"]
      LK -->|yes| WIN["tuned winner:<br/>CK, CKTile, ASM or Opus"]
    end
    DEF --> GPU["AMD Instinct MI300X VF<br/>gfx942, 304 compute units"]
    WIN --> GPU
  end
```

图里画的是：两次运行的每条路径都经过 aiter 的同一个入口到达 GPU，查表结果决定用默认 kernel 还是调好的 kernel。这是本章自绘的示意图，名称取自[实现效果](#实现效果)里链接的运行文件；图中文字保留英文，与运行文件里的名称一致。

开始之前要知道的几件事：

- **在哪里跑的。** 2026 年 12 月 14 日在一台 Azure `Standard_ND96isr_MI300X_v5` Spot 虚拟机（美国西部）上跑了两次，只用 GPU 0，它报告自己是 `AMD Instinct MI300X VF`、gfx942、304 个计算单元（[`env/device.txt`](runs/2026-12-14_kernel_selection_by_shape/env/device.txt)）。容器 `lmsysorg/sglang-rocm:v1.0.0-rocm724-mi30x-20261213`，按摘要 `sha256:44fdf7c5890b946786ed00b5647d190a28131f58296e02ee983e103b5f2d7b89` 核对过（[`env/image_digest.txt`](runs/2026-12-14_kernel_selection_by_shape/env/image_digest.txt)），里面是 `torch 2.11.0+rocm7.2`、aiter 提交 [`09497204a230a265b419f27965563ed5325c9562`](https://github.com/ROCm/aiter/tree/09497204a230a265b419f27965563ed5325c9562)、SGLang 提交 [`91375a40bad297c9d15158ff90e2659456a401df`](https://github.com/sgl-project/sglang/tree/91375a40bad297c9d15158ff90e2659456a401df)。每次运行都是开机、跑完把结果拷回并核对 SHA-256、再释放虚拟机（[`runs/runs.json`](runs/runs.json)）。
- **哪些是我们的，哪些不是。** kernel、调优器和查表属于 aiter（MIT 许可证），服务端属于 SGLang（Apache-2.0）。四个形状和结果 3 的计时方法参照了 AMD 工程师的做法，在 aiter 官方仓库里都能查到：形状在 [Qwen3.5-397B 的调优表](https://github.com/ROCm/aiter/blob/09497204a230a265b419f27965563ed5325c9562/aiter/configs/model_configs/a8w8_blockscale_bpreshuffle_tuned_gemm_qwen3.5_397b.csv)里，计时方法在[这个测试脚本](https://github.com/ROCm/aiter/blob/a3ecc8942622c446c818797685d0bba8dd9004f1/op_tests/multigpu_tests/bench_fused_ar_rms_gemma.py#L25-L28)里。脚本是我们写的，数字都是我们自己测的；17,408 这个例子、六条路对比、整模型客户端和结果 6 里改的那一行是我们的。哪些内容是别人的、用什么许可证，列在 [`NOTICE.md`](NOTICE.md) 里。这里没有任何内容代表 AMD 的立场。
- **数字的含义。** 结果 3 把每个 kernel 连续 30 次调用录进一个 HIP graph，默认和调好的两个 graph 交替重放 7 轮，报告每次调用时间的中位数；加速比是 7 个成对比值的中位数。超出容差的比例，指与 PyTorch 参考结果相比落在 `atol = rtol = 0.01` 以外的输出占比（aiter `checkAllclose` 的默认值）。结果 4 用四种计时方法比较同一批 kernel。
- **部分程序输出是中文。** 这两次运行是为一期中文视频做的，有几个脚本打印中文标签。
- **运行文件改了什么。** 两次运行的 `progress.log` 和 `logs/host_env.log` 里的虚拟机主机名换成了 `mi300x-vm`。没有放进来的：Python 包清单、SGLang 的 `--help` 全文、SGLang 服务端日志、上游源码的副本、profiler 跟踪文件和编译出的 code object（380 MB）；结果 2 用到的 8 份反汇编保留。每个运行目录里的 `SHA256SUMS.txt` 是虚拟机上在这些改动之前写的清单；`published_files.sha256` 对应公开的文件。
- **没有覆盖的。** 单次矩阵乘只测了一组 N、K；没有读占用率和缓存计数器；没有测别的 GPU、多卡和带负载的服务吞吐。整模型的数字是单个请求、批大小为 1。

## 实现效果

六个结果，按工作的顺序：

1. [没有调好的表时，四个 M 都用同一个默认 CK kernel](#结果-1没有调好的表时四个-m-都用同一个默认-ck-kernel)：aiter 自带的表里没有 gfx942、304 个计算单元的行，四个形状都打印 `not found tuned config`，启动的都是 CK 64×64×128；每个输出都是 17,408。
2. [调优器每个形状试 135 个 kernel，选出四个不同的赢家](#结果-2调优器每个形状试-135-个-kernel选出四个不同的赢家)：CK 18 个、CKTile 80 个、ASM 36 个（6 个 kernel × 6 种 split-K）、Opus 1 个，540 个全部通过；赢家是 CKTile 16×64×512（M = 1）、ASM 128×128（M = 1,024）、Opus 128×128×128（M = 4,096 和 16,384）。调优这一步用了 1,073.1 秒，其中 984.2 秒在编译一个模块。跑过的 8 个 kernel 用的是同一条 MFMA 指令。
3. [用调好的表，矩阵乘快 1.21 到 1.61 倍](#结果-3用调好的表矩阵乘快-121-到-161-倍)：M = 1 从 9.16 降到 5.70 µs，1,024 从 31.15 降到 23.58 µs，4,096 从 100.70 降到 82.41 µs，16,384 从 380.46 降到 301.37 µs。
4. [M = 1 时，计时方法决定谁赢](#结果-4m--1-时计时方法决定谁赢)：按调优器的方式轮换 101 份输入，CKTile 赢（7.26 对 7.62 µs）；只用一份输入，CK 16×64×256 赢（4.84 对 6.35 µs）。101 份输入约 848 MB，比 GPU 256 MB 的最后一级缓存大。
5. [CK 对比 SGLang 的 Triton kernel、PyTorch、torch.compile 和 BF16](#结果-5ck-对比-sglang-的-triton-kernelpytorchtorchcompile-和-bf16)：aiter 默认的 CK kernel 比 SGLang 的 Triton kernel 快 1.80 到 1.99 倍，比 PyTorch 参考代码快 6.55 到 10.88 倍；不量化的 BF16 在 M = 1 更快（7.45 对 9.38 µs），在 M = 16,384 更慢（365.90 对 327.10 µs）。
6. [Qwen3-1.7B-FP8 整模型里，表让 decode 快 1.56 倍、prefill 慢 14%](#结果-6qwen3-17b-fp8-整模型里表让-decode-快-156-倍prefill-慢-14)：镜像原样打开 aiter 时服务起不来（`Weights and activations should have the same dtype!`）；改一行之后，decode 每个 token 用默认 kernel 是 3.055 ms、用表是 1.953 ms，1,024 个 token 的 prefill 分别是 31.57 ms 和 36.06 ms。

出处：结果 1 到 3 来自第一次运行 [`runs/2026-12-14_kernel_selection_by_shape/`](runs/2026-12-14_kernel_selection_by_shape/)：脚本在 [`src/`](runs/2026-12-14_kernel_selection_by_shape/src/)，与运行时一字不差（虚拟机脚本是 [`src/run_vm.sh`](runs/2026-12-14_kernel_selection_by_shape/src/run_vm.sh)），原始输出在 [`logs/`](runs/2026-12-14_kernel_selection_by_shape/logs/) 和 [`out/`](runs/2026-12-14_kernel_selection_by_shape/out/)，退出码在 [`steps.tsv`](runs/2026-12-14_kernel_selection_by_shape/steps.tsv)，反汇编在 [`analysis/isa/`](runs/2026-12-14_kernel_selection_by_shape/analysis/isa/)。结果 4 到 6 来自当晚的第二次运行 [`runs/2026-12-14_timing_paths_whole_model/`](runs/2026-12-14_timing_paths_whole_model/)，目录结构相同；它的 `steps.tsv` 记了这次运行的三轮，同一步以最后一行为准。

### 结果 1：没有调好的表时，四个 M 都用同一个默认 CK kernel

[`src/example_17408.py`](runs/2026-12-14_kernel_selection_by_shape/src/example_17408.py) 造出例子，按块量化，用 aiter 的 `shuffle_weight` 重排权重，调用 aiter 的生产入口 `gemm_a8w8_blockscale_bpreshuffle`，再用 `torch.profiler` 记下跑的是哪个 kernel。设了 `AITER_LOG_TUNED_CONFIG=1`，aiter 会打印查表结果。M = 1 的输出（[`logs/ex_default_1.log`](runs/2026-12-14_kernel_selection_by_shape/logs/ex_default_1.log)，长行截断）：

```text
[aiter] shape is M:1, N:4096, K:2048, not found tuned config in /tmp/aiter_configs/a8w8_blockscale_bpreshuffle_tuned_gemm.csv, will use default config!
M=1 N=4096 K=2048  device=AMD Instinct MI300X VF  CU=304
xq[0,0]=240  x_scale[0,:3]=[0.004167, 0.008333, 0.0125]
wq[0,0]=240  w_scale[0,0]=0.004167
kernel: void ck::kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffle<...>
y[0,5]=17408  all 17408: True
```

MI300X 上的 FP8 是 `float8_e4m3fnuz`，最大值 240，所以每块里最大的数量化成 240，scale 等于这个最大值除以 240：`x` 的第一段（全是 1）得到 1/240 = 0.004167，第二段（全是 2）得到 0.008333。四个 M 查表都落空：

| M（token 数） | aiter 查表 | 实际跑的 kernel | workgroup 数 × 每组线程数 | 每个输出都是 17,408 |
|---|---|---|---|---|
| 1 | 没找到 | 默认 CK，分块 64×64×128 | 64 × 256 | 是 |
| 1,024 | 没找到 | 同一个 kernel | 1,024 × 256 | 是 |
| 4,096 | 没找到 | 同一个 kernel | 4,096 × 256 | 是 |
| 16,384 | 没找到 | 同一个 kernel | 16,384 × 256 | 是 |

查表那一行在 `logs/ex_default_<M>.log`；workgroup 数来自 [`out/ab_all.json`](runs/2026-12-14_kernel_selection_by_shape/out/ab_all.json) 里 `kernels_default` 的 `grid` 和 `block` 字段。这个 kernel 就是 aiter [`gemm_a8w8_blockscale_bpreshuffle.cu`](https://github.com/ROCm/aiter/blob/09497204a230a265b419f27965563ed5325c9562/csrc/ck_gemm_a8w8_blockscale_bpreshuffle/gemm_a8w8_blockscale_bpreshuffle.cu) 里写明的默认 kernel（default heuristic kernel）。M = 1 时，它的 64 行分块算了 64 行，只用到其中 1 行。

### 结果 2：调优器每个形状试 135 个 kernel，选出四个不同的赢家

调优器是 aiter 自带的脚本，在 GPU 0 上把 gfx942 能用的 kernel 家族全部试一遍（[`src/run_vm.sh`](runs/2026-12-14_kernel_selection_by_shape/src/run_vm.sh) 的 `tune` 步）：

```bash
python3 csrc/ck_gemm_a8w8_blockscale/gemm_a8w8_blockscale_tune.py -i /work/src/untuned.csv \
  -o /work/out/tune/tuned_all.csv -o2 /work/out/tune/profile_all.csv \
  --preshuffle --libtype all -k --mp 1 --shape_grouped -v
```

| M（token 数） | 候选：CK / CKTile / ASM / Opus | 通过调优器检查 | 赢家 | 调优器测得的赢家时间 |
|---|---|---|---|---|
| 1 | 18 / 80 / 36 / 1 | 135 个全过 | CKTile 16×64×512 | 7.08 µs |
| 1,024 | 18 / 80 / 36 / 1 | 135 个全过 | ASM 128×128，split-K 1 | 27.61 µs |
| 4,096 | 18 / 80 / 36 / 1 | 135 个全过 | Opus 128×128×128 | 89.94 µs |
| 16,384 | 18 / 80 / 36 / 1 | 135 个全过 | Opus 128×128×128 | 319.05 µs |

个数在 [`logs/derive.log`](runs/2026-12-14_kernel_selection_by_shape/logs/derive.log)，赢家在 [`out/tune/tuned_all.csv`](runs/2026-12-14_kernel_selection_by_shape/out/tune/tuned_all.csv)，每个候选的时间在 [`out/tune/profile_all.csv`](runs/2026-12-14_kernel_selection_by_shape/out/tune/profile_all.csv)。36 个 ASM 候选是 6 个 kernel 各配 6 种 split-K。

时间：`tune` 这一步用了 1,073.1 秒（[`steps.tsv`](runs/2026-12-14_kernel_selection_by_shape/steps.tsv)），[`logs/tune.log`](runs/2026-12-14_kernel_selection_by_shape/logs/tune.log) 记了时间花在哪：`finish build [module_gemm_a8w8_blockscale_bpreshuffle_tune], cost 984.2s`。这个模块是调优器在自己的工作进程里编译的，只用了一个编译任务，第二次运行 `run_vm.sh` 里 `prebuild_ck` 那一步的注释记了这件事。第二次运行在调优前用 `AITER_MAX_JOBS=72` 先编好同一个模块，用了 74.2 秒（[`prebuild_ck.log`](runs/2026-12-14_timing_paths_whole_model/logs/prebuild_ck.log)）；调 Qwen3-1.7B 一层的 8 个形状用了 128.58 秒（[`tune_model.log`](runs/2026-12-14_timing_paths_whole_model/logs/tune_model.log)）。

这些 kernel 的差别在分块形状，不在做乘法的那条指令。这次运行里跑过的 8 个 kernel 的 code object 用 `llvm-objdump` 反汇编后，每个都只用 `v_mfma_f32_16x16x32_fp8_fp8` 这一条 MFMA 指令（[`analysis/isa/`](runs/2026-12-14_kernel_selection_by_shape/analysis/isa/)，条数见 [`excerpts.log`](runs/2026-12-14_kernel_selection_by_shape/analysis/isa/excerpts.log)）：

| Kernel | 反汇编文件 | 代码里的 MFMA 指令条数 |
|---|---|---|
| 默认 CK 64×64×128，同一个 code object 里的两个变体 | `dis_ck_default.s`、`dis_ck_default_m1.s` | 64 和 64 |
| CK 16×64×256 | `dis_ck_16x64x256.s` | 32 |
| CKTile 16×64×512 | `dis_cktile_16x64x512.s` | 64 |
| ASM 128×128 | `dis_asm_128x128.s` | 384 |
| CK 64×256×128 | `dis_ck_64x256x128.s` | 256 |
| CK 64×128×128 | `dis_ck_64x128x128.s` | 128 |
| Opus 128×128×128 | `dis_opus_128x128x128.s` | 96 |

CK 16×64×256、CK 64×256×128 和 CK 64×128×128 跑在另一组只允许 CK 和 ASM 的对比里（[`out/tune/tuned_ckasm.csv`](runs/2026-12-14_kernel_selection_by_shape/out/tune/tuned_ckasm.csv)、[`out/ab_ckasm.json`](runs/2026-12-14_kernel_selection_by_shape/out/ab_ckasm.json)）。

### 结果 3：用调好的表，矩阵乘快 1.21 到 1.61 倍

[`src/ab_graph.py`](runs/2026-12-14_kernel_selection_by_shape/src/ab_graph.py) 用调优器自己的随机数据（种子 0），把默认 kernel 的 30 次调用录进一个 HIP graph，把用表的 30 次调用录进另一个，两个交替重放 7 轮。只计矩阵乘：量化和权重重排在录 graph 之前做完。结果（[`out/ab_all.json`](runs/2026-12-14_kernel_selection_by_shape/out/ab_all.json)）：

| M（token 数） | 默认 CK，每次调用 µs | 调好的表，每次调用 µs | 表里选的 kernel | 加速比（7 个成对比值的中位数） | 超出容差的输出占比，默认 / 用表 |
|---|---|---|---|---|---|
| 1 | 9.16 | 5.70 | CKTile 16×64×512 | 1.61 倍 | 0% / 0% |
| 1,024 | 31.15 | 23.58 | ASM 128×128 | 1.32 倍 | 0% / 0% |
| 4,096 | 100.70 | 82.41 | Opus 128×128×128 | 1.21 倍 | 0% / 0.23% |
| 16,384 | 380.46 | 301.37 | Opus 128×128×128 | 1.26 倍 | 0% / 0.27% |

Opus kernel 有 0.23% 和 0.27% 的输出落在 0.01 容差以外；调优器自己的检查给它记的是 0.0021 和 0.0028（`tuned_all.csv` 的 `errRatio`），并接受了它。用表时，aiter 的日志会写出它找到的那一行，例如 [`logs/ex_table_1.log`](runs/2026-12-14_kernel_selection_by_shape/logs/ex_table_1.log) 里的 `found padded_M: 1, N:4096, K:2048 is tuned on cu_num = 304`，四个 M 的例子仍然都打印 17,408。

### 结果 4：M = 1 时，计时方法决定谁赢

调优器给 CKTile 测的是 7.08 µs，结果 3 测的是 5.70 µs；而且 M = 1 时两个 kernel 的名次在两边是反的：调优器里 CKTile 16×64×512 胜过 CK 16×64×256（7.08 对 7.56 µs，[`derive.log`](runs/2026-12-14_kernel_selection_by_shape/logs/derive.log)），而在只允许 CK 和 ASM 的对比里，这个 CK kernel 跑出 4.11 µs。[`src/timing_methods.py`](runs/2026-12-14_timing_paths_whole_model/src/timing_methods.py) 用四种方法给同一批 kernel 计时，每种测三遍：

- **A**：调优器原样，`torch.profiler`，101 次调用，每次用自己那一份输入。
- **B**：同一个函数，所有调用共用一份输入。
- **C**：HIP graph 里同一份输入调用 30 次，和结果 3 一样。
- **D**：HIP graph 里 101 次调用，轮流用 101 份输入。

三遍的中位数，每次调用 µs（[`logs/timing_methods.log`](runs/2026-12-14_timing_paths_whole_model/logs/timing_methods.log)、[`out/timing_methods.json`](runs/2026-12-14_timing_paths_whole_model/out/timing_methods.json)）：

| Kernel（M） | A：调优器，101 份 | B：一份 | C：HIP graph，一份 | D：HIP graph，101 份 |
|---|---|---|---|---|
| 默认 CK 64×64×128（M = 1） | 13.67 | 10.06 | 9.21 | 12.37 |
| CK 16×64×256（M = 1） | 7.62 | 4.84 | 4.16 | 6.43 |
| CKTile 16×64×512（M = 1） | 7.26 | 6.35 | 5.75 | 6.53 |
| 默认 CK 64×64×128（M = 16,384） | 401.82 | 390.84 | 382.20 | 391.67 |
| Opus 128×128×128（M = 16,384） | 322.99 | 308.39 | 302.14 | 320.28 |

只有方法 A 让 CKTile 排在前面。从 A 到 B 只去掉了输入轮换，CK 16×64×256 少了 2.78 µs，CKTile 只少 0.91 µs。M = 1 时一份输入加输出是 8,400,960 字节，A 的 101 份约 848 MB，比 MI300X 256 MB 的最后一级缓存大（[AMD 规格页](https://www.amd.com/en/products/accelerators/instinct/mi300/mi300x.html)）；只用一份时，权重在两次调用之间一直留在这个缓存里。所以 M = 1 时这两个 kernel 谁快，取决于权重是不是已经在缓存里。M = 16,384 时四种方法的名次一致。模型里每一层读的都是自己的权重，这更接近 A 和 D 而不是 B 和 C，这一点是我们的推断，没有测。

### 结果 5：CK 对比 SGLang 的 Triton kernel、PyTorch、torch.compile 和 BF16

[`src/torch_paths.py`](runs/2026-12-14_timing_paths_whole_model/src/torch_paths.py) 用六种方式跑这个例子，检查每个输出都是 17,408，并在 HIP graph 里计时（30 次调用、7 轮、取中位数），所以这些时间只在这张表里互相可比（[`logs/torch_paths.log`](runs/2026-12-14_timing_paths_whole_model/logs/torch_paths.log)、[`out/torch_paths.json`](runs/2026-12-14_timing_paths_whole_model/out/torch_paths.json)）：

| 路径 | 每次调用的 kernel 数 | M = 1，µs | M = 1,024，µs | M = 4,096，µs | M = 16,384，µs |
|---|---|---|---|---|---|
| aiter CK 默认 kernel（FP8） | 1 | 9.38 | 26.75 | 83.98 | 327.10 |
| SGLang Triton `w8a8_block_fp8_matmul_triton`（FP8，默认配置） | 1 | 17.12 | 48.08 | 169.71 | 596.26 |
| PyTorch eager：调优器的参考实现 `run_torch`（先在 FP32 里乘回 scale，再 `F.linear`） | 8 | 102.12 | 230.83 | 626.25 | 2136.83 |
| 同一个 `run_torch` 交给 `torch.compile` | 4 | 44.23 | 149.09 | 517.37 | 1945.86 |
| BF16 `F.linear`，不量化（hipBLASLt） | 1 | 7.45 | 33.91 | 86.10 | 365.90 |
| BF16 `F.linear` 加 `torch.compile(mode="max-autotune-no-cudagraphs")` | 1 | 6.50 | 34.10 | 90.66 | 368.56 |

每条路、每个 M 都打印 `y[0,5]=17408` 和 `全是 17408: True`。脚本把每个时间折算成 CK 的倍数：SGLang 的 Triton kernel 是 CK 的 1.80 到 1.99 倍，PyTorch eager 是 6.55 到 10.88 倍，`torch.compile` 是 4.71 到 6.16 倍。`torch.compile` 没能把 CK kernel 加进候选：Inductor 的 CK 后端找到了 `ck4inductor`，但报 `CK library path .../gemm_universal does not exist`（[`logs/torch_ck_probe.log`](runs/2026-12-14_timing_paths_whole_model/logs/torch_ck_probe.log)）。

### 结果 6：Qwen3-1.7B-FP8 整模型里，表让 decode 快 1.56 倍、prefill 慢 14%

模型是 `Qwen/Qwen3-1.7B-FP8`，revision `1641e6c1b620b7ed7e8711b443990429a23b1b99`，块 FP8 128 × 128，由 SGLang 在 GPU 0 上提供服务（[`src/get_model.py`](runs/2026-12-14_timing_paths_whole_model/src/get_model.py)、[`src/e2e_server.sh`](runs/2026-12-14_timing_paths_whole_model/src/e2e_server.sh)）。一层有四种矩阵乘形状，N × K 分别是 4,096 × 2,048（QKV，就是贯穿的例子）、2,048 × 2,048（输出投影）、12,288 × 2,048（gate 和 up）、2,048 × 6,144（down）。调优器在 M = 1（单个请求的 decode）和 M = 1,024（1,024 个 token 的 prefill）上调了这四种形状，共 8 行，在 [`out/tune/tuned_model.csv`](runs/2026-12-14_timing_paths_whole_model/out/tune/tuned_model.csv)。

**镜像原样，打开 aiter 时服务起不来。** 三遍 aiter 运行都停在录 decode 的 HIP graph 上（[`logs/e2e_aiter_default.log`](runs/2026-12-14_timing_paths_whole_model/logs/e2e_aiter_default.log)）：

```text
Exception: Capture cuda graph failed: gemm_a8w8_blockscale_bpreshuffle failed for shape M=512, N=2048, K=6144, dtype=torch.bfloat16, config=None: Weights and activations should have the same dtype!
```

这句报错来自 [aiter `gemm_a8w8_blockscale_bpreshuffle.cu`](https://github.com/ROCm/aiter/blob/09497204a230a265b419f27965563ed5325c9562/csrc/ck_gemm_a8w8_blockscale_bpreshuffle/gemm_a8w8_blockscale_bpreshuffle.cu#L72) 的第一个 `TORCH_CHECK`，它要求激活和权重是同一种 FP8 类型。N = 2,048、K = 6,144 是 down 投影；打开 aiter 的 decode 里，SGLang 用 `silu_mul_fp8_group_quant` 量化它的输入，而这个函数的[第 54 行](https://github.com/sgl-project/sglang/blob/91375a40bad297c9d15158ff90e2659456a401df/python/sglang/kernels/ops/activation/silu_mul_fp8_group_quant.py#L54)把类型写死成 `torch.float8_e4m3fn`，MI300X 上的权重却是 `float8_e4m3fnuz`。SGLang 的 Triton 后端能起服务、能跑（[`logs/e2e_triton.log`](runs/2026-12-14_timing_paths_whole_model/logs/e2e_triton.log)）。[`src/patch_fusion_dtype.sh`](runs/2026-12-14_timing_paths_whole_model/src/patch_fusion_dtype.sh) 在容器里只改了这一行（[`logs/patch_fusion_dtype.log`](runs/2026-12-14_timing_paths_whole_model/logs/patch_fusion_dtype.log)）：

```diff
-    dtype = torch.float8_e4m3fn
+    dtype = torch.float8_e4m3fnuz if "gfx94" in torch.cuda.get_device_properties(x.device).gcnArchName else torch.float8_e4m3fn
```

**改完之后**，[`src/e2e_client.py`](runs/2026-12-14_timing_paths_whole_model/src/e2e_client.py) 对每个服务发同样的请求：1,024 个 token 的输入只生成 1 个 token（5 次中位数），decode 每个 token 的时间是 `(生成 257 个 token 的时间 − 生成 1 个的时间) ÷ 256`（5 次中位数）（[`out/e2e/`](runs/2026-12-14_timing_paths_whole_model/out/e2e/)）：

| 服务 | decode，每个 token ms | 1,024 个 token 的 prefill，ms |
|---|---|---|
| SGLang Triton 后端（`--fp8-gemm-backend triton`） | 5.126 | 33.65 |
| aiter，默认 kernel | 3.055 | 31.57 |
| aiter 加调好的表 | 1.953 | 36.06 |
| aiter，默认 kernel，再跑一遍 | 3.059 | 31.24 |

用表之后 decode 快到 1.56 倍（3.055 ÷ 1.953），prefill 多用 14% 的时间（36.06 ÷ 31.57）。prefill 为什么变慢没有测出来：服务端的 `/start_profile` 返回 `HTTP Error 403: Forbidden`，没有 kernel 级记录。表里只有 M = 1 和 M = 1,024 两种；用表那一遍的 aiter 查表日志统计为 `found 8  not found 212`，没找到的都是别的 M（例如 12、104、112），用的是默认 kernel（[`logs/e2e_aiter_table_fix.log`](runs/2026-12-14_timing_paths_whole_model/logs/e2e_aiter_table_fix.log)）。

三个提示词（`The capital of France is`、一句问矩阵乘法是什么的中文，和 `def fibonacci(n):`）的贪心输出也在这几个 JSON 里。代码那个提示词四遍生成的 64 个 token 完全一样，两遍默认 kernel 的三段输出也完全一样。另外两个提示词在默认 kernel 和用表之间措辞不同（`Paris. The capital of Spain is Madrid.` 对 `Paris. The capital of the United States is Washington, D.C.`）。

表里有一行会让部分输出少一格 BF16。M = 1、N = 2,048、K = 6,144 这一行，调优器选了 ASM 32×128、split-K 8。每个输出应是 150,528，而 BF16 在 131,072 到 262,144 之间每格是 1,024。用这一行调用 5 次，2,048 个输出里分别有 1,408、0、1,024、128、544 个是 149,504；同一个 kernel 改成 split-K 1，5 次的 2,048 个输出全是 150,528（[`logs/splitk_probe.log`](runs/2026-12-14_timing_paths_whole_model/logs/splitk_probe.log)、[`logs/table_check.log`](runs/2026-12-14_timing_paths_whole_model/logs/table_check.log)）。少的这一格比准确值低 0.68%。8 份部分和的相加顺序每次调用不同，这是我们的推断，没有读这个 kernel 的代码。

### 耗时与费用

| 运行（日期，北京时间） | 跑了什么 | 虚拟机时间（运行到释放） | 按 Spot 目录价的费用 |
|---|---|---|---|
| 12 月 14 日 18:24:59–19:02:23 | 结果 1 到 3 | 37.4 分钟 | 8.28 美元 |
| 12 月 14 日 22:31:00–23:07:44，三轮 | 结果 4 到 6 | 36.73 分钟 | 8.13 美元 |

价格：`ND96isrMI300Xv5 Spot`，美国西部，每小时 13.287124 美元，2026 年 12 月 14 日从 Azure Retail Prices API 读取（[`runs/price_20261214.txt`](runs/price_20261214.txt)）；费用是虚拟机时间乘以价格，不是账单记录。时间和校验和在 [`runs/runs.json`](runs/runs.json)。

## 操作步骤

第 1 步在任何装了 Git 和 Python 3 的机器上都能跑。第 2、3 步需要一台 Azure `Standard_ND96isr_MI300X_v5` 虚拟机（或别的带 8 块 MI300X 和 ROCm 驱动的主机）、Docker 和免密 `sudo`；每一步原样执行这里跑过的一个虚拟机脚本。

### 1. 获取文件并核对

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/MI300X-GEMM-Kernel-Selection-by-Shape
cd DL-Algorithm-Insights/GPU-Kernel-Stack-And-Toolchain/MI300X-GEMM-Kernel-Selection-by-Shape
(cd runs/2026-12-14_kernel_selection_by_shape && sha256sum --quiet -c published_files.sha256) && echo RUN1_OK
(cd runs/2026-12-14_timing_paths_whole_model && sha256sum --quiet -c published_files.sha256) && echo RUN2_OK
python3 -m pip install matplotlib
python3 images/make_chart.py
```

预期：打印 `RUN1_OK`、`RUN2_OK` 和 `WROTE tuned-table-vs-default.png`；图从 `out/ab_all.json` 和 `out/e2e/*.json` 重画：

<img src="images/tuned-table-vs-default.png" width="900" alt="三张柱状图。左：N 4,096、K 2,048 的一次 FP8 矩阵乘，aiter 调好的表相对默认 CK kernel 的加速比：M 1 为 1.61 倍（9.16 到 5.70 微秒，CKTile 16x64x512），M 1,024 为 1.32 倍（31.15 到 23.58，ASM 128x128），M 4,096 为 1.21 倍（100.70 到 82.41，Opus 128x128x128），M 16,384 为 1.26 倍（380.46 到 301.37，Opus）。中：Qwen3-1.7B-FP8 decode 每个 token 的毫秒数：SGLang Triton 5.126，aiter 默认 3.055，aiter 加调好的表 1.953。右：1,024 个 token 的 prefill 毫秒数：33.65、31.57、36.06。">

以 `FAILED` 结尾的行，指出的是与公开版本不同的文件。

### 2. 重跑第一次运行（结果 1 到 3）

```bash
sudo mkdir -p /mnt/gemm-shape && sudo chown "$USER" /mnt/gemm-shape
cp -r runs/2026-12-14_kernel_selection_by_shape/src /mnt/gemm-shape/
bash /mnt/gemm-shape/src/run_vm.sh
tail -n 1 /mnt/gemm-shape/progress.log
column -t -s $'\t' /mnt/gemm-shape/steps.tsv
```

预期：`progress.log` 最后一行以 `ALL_DONE core=PASS` 结尾，`steps.tsv` 每一行 rc 都是 0，`/mnt/gemm-shape/out/` 里有 `ab_all.json` 和 `tune/tuned_all.csv`，可以和本目录对照。脚本会拉镜像（这里用了 281.4 秒）并核对摘要，等到 8 块 gfx942 GPU 都能看到，再跑调优器（这里用了 1,073.1 秒）。摘要不符时脚本停下，`progress.log` 里写 `DIGEST_MISMATCH`。换一台虚拟机，两个候选很接近时调优器可能选出别的赢家；先对照结果 4，再判断是不是退步。

### 3. 重跑第二次运行（结果 4 到 6）

```bash
sudo mkdir -p /mnt/gemm-r2 && sudo chown "$USER" /mnt/gemm-r2
cp -r runs/2026-12-14_timing_paths_whole_model/src /mnt/gemm-r2/
bash /mnt/gemm-r2/src/run_vm.sh
tail -n 1 /mnt/gemm-r2/progress.log
column -t -s $'\t' /mnt/gemm-r2/steps.tsv
```

预期：镜像原样的 `e2e_aiter_default`、`e2e_aiter_table`、`e2e_aiter_default2` 三步 rc 为 1，报结果 6 里那个类型错误；随后 `patch_fusion_dtype` 和三个 `_fix` 步 rc 为 0。最后一行以 `ALL_DONE core=PASS_WITH_FIX_EXCEPT_table_check` 结尾；如果 split-K 8 那一行在 `table_check` 里碰巧全对，则是 `core=PASS_WITH_FIX`。下载模型要能访问 Hugging Face；`get_model.py` 会按 SHA-256 核对两个模型文件并打印 `MODEL_OK`。

### 某一步停下来时

- `wait_gpus` rc 为 1：900 秒内看到的 gfx942 GPU 不到 8 块；在主机上查 `rocminfo`。
- 某一步报 `not present in the compiled registry`：调好的表里写的 kernel 不在已编译的 aiter 模块里；脚本会用 `AITER_REBUILD=1` 重编一次（`run_vm.sh` 里的 `rebuild_if_needed`）。
- 改完之后 `e2e_*` 仍是 rc 1：看对应的 `logs/e2e_<名字>.log`；服务端日志在虚拟机上的 `logs/e2e_<名字>_server.log`。
