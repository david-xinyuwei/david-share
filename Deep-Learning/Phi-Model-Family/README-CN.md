# Phi 模型家族：Phi-4、Phi-3.5-MoE、Phi-3.5-mini 与 Phi-3 的架构、4-bit 量化与微调实践

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Phi--4%20%C2%B7%20Phi--3.5--MoE%20%C2%B7%20Phi--3.5--mini%20%C2%B7%20Phi--3-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-2x%20H100%20NVL%20%C2%B7%201x%20A100%2080GB-0078D4)](#实现效果)
[![书籍](https://img.shields.io/badge/%E4%B9%A6%E7%B1%8D-%E8%BE%B9%E7%BC%98%E4%BE%A7AI%E5%B0%8F%E6%A8%A1%E5%9E%8B%20%E7%AC%AC4%E7%AB%A0-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-16%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](readme.md)

## 目的

在消费级显卡或单机云端 GPU 上部署并微调 Microsoft Phi 系列小语言模型，需要明确的架构规模、4-bit 权重显存、vLLM 吞吐以及微调硬件预算。本目录整理了 **Phi-4**（`14B`）、**Phi-3.5-MoE-instruct**（`41.9B`）、**Phi-3.5-mini-instruct**（`3.82B`）与 **Phi-3-mini** 的架构分析、4-bit 量化实验和微调记录。同时，本目录也是《边缘侧AI小模型训练、优化与部署》（*Edge-Side AI: Training, Optimizing and Deploying Small Models*，机械工业出版社，2026）第 4 章 §4.2 引用的配套项目目录；为保持书中印刷路径有效，根目录保留 `readme.md`、`README-CN.md` 文件名与 `images/` 路径不变。

本次整理围绕 5 个问题展开：

1. Phi-4（`14B`）经 Auto-Round GPTQ 4-bit 量化后，在 vLLM 下占用多少显存，吞吐达到多少？
2. Phi-4 的架构参数、训练数据与算力规模，以及双卡 `bf16` 全参数微调配置是什么？
3. Phi-3.5-MoE-instruct（`41.9B`）的 `16` 个专家如何构成，4-bit 推理与 QLoRA 微调各需要多大显存？
4. Phi-3.5-mini-instruct（`3.82B`）在通用对话和 Python 代码指令数据集上的 4-bit QLoRA 微调效果如何？
5. BitsAndBytes、GPTQ 与 AWQ 三种 4-bit 训练后量化在 Phi-3-mini 上有何差异，Phi-3-mini QLoRA 的损失曲线如何变化？

5 个问题的结论在[实现效果](#实现效果)。包含全部代码清单、量化原理解释和原始截图的完整旧指南已迁至 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)；离线测试说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。要运行离线参数、显存与日志核算脚本或按清单执行 GPU 实验，见[操作步骤](#操作步骤)。

<img src="images/wx-7e259c30c48f.webp" width="900" alt="Microsoft Phi-4 Technical Report 标准评测基准表，对比 phi-4 (14B) 与 phi-3 (14B)、Qwen 2.5 (14B 与 72B)、GPT-4o-mini、Llama-3.3 (70B)、Claude 3.5 Sonnet、GPT-4o 及 Gemini Pro 1.5 在 12 个基准上的得分：phi-4 在 MMLU 得 84.8，GPQA 得 56.1，MATH 得 80.4，HumanEval 得 82.6，HumanEval+ 得 82.8，平均分 69.5。">

图里展示的是 Microsoft Phi-4 Technical Report 中的官方评测基准对比表，收录于 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)。在 `14B` 参数规模下，Phi-4 在 MMLU 得 `84.8`、GPQA 得 `56.1`（高于 GPT-4o 的 `49.9`）、MATH 得 `80.4`（高于 GPT-4o 的 `74.6`）、HumanEval 得 `82.6`、HumanEval+ 得 `82.8`，12 项平均分为 `69.5`。

开始之前要知道 4 点：

- **日期与版本快照。** 本仓库克隆中的最早提交日期为 `2026-06-15`；原文包含 `2024-10-31` 数据集文件名（`Phi3.5_20241031_1question.csv`）、`12-22` 的 vLLM 日志以及 Phi-3.5-MoE 的 `transformers 4.43.3`。所有库接口（`auto_round`、`vllm`、`optimum.gptq`、`autoawq`、`trl`、`peft`、`bitsandbytes`）均对应原始记录时的版本，未作后续更新。
- **保留书中路径。** 第 4 章 §4.2 引用的路径（`readme.md`、`README-CN.md` 与 `images/`）均保留原位；原有长文完整迁至 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 与 [`docs/EXPLANATION.md`](docs/EXPLANATION.md)。
- **离线验证与 GPU 清单边界。** 原目录仅包含文章、代码清单与截图，不含私有训练数据集；[`examples/phi_model_specs.py`](examples/phi_model_specs.py) 与 [`tests/test_offline.py`](tests/test_offline.py) 仅用 Python 标准库离线运行，用于核对所有参数量、权重显存和日志算术。
- **实测硬件环境。** Phi-4 量化运行于 `1× NVIDIA H100 NVL`（`95,830 MiB`，驱动 `560.35.03`，CUDA `12.6`），vLLM 推理运行于 `1× NVIDIA A100 80GB PCIe`（`81,920 MiB`，驱动 `560.35.03`，CUDA `12.6`），全参数微调运行于 `2× NVIDIA H100 NVL`（单卡 `95,830 MiB`，驱动 `550.120`，CUDA `12.4`）；Phi-3.5-mini 代码微调运行于 `1× NVIDIA H100 NVL`（`95,830 MiB`，驱动 `535.183.01`，CUDA `12.2`）。

## 实现效果

按工作的先后顺序，5 个结果：

1. [Phi-4 4-bit Auto-Round GPTQ 量化与 vLLM 吞吐](#结果-1phi-4-4-bit-auto-round-gptq-量化与-vllm-吞吐)：`4`-bit 权重加载占 `8.5107 GB`（`8.51 GiB`），在 `11.89 GiB` 的 vLLM 预算内留出 `2.18 GiB` KV Cache（`715` 个 GPU blocks，`2048` tokens 并发 `5.59x`），`7` 条中英文提示（共 `1152` tokens）耗时 `4.4306` 秒，速度 `260.01` tokens/sec（`1.58` requests/sec）。
2. [Phi-4 架构、训练规模与双卡全参微调](#结果-2phi-4-架构训练规模与双卡全参微调)：`14B` 参数、`40` 层、`100,352` 词表、`16,000` token 上下文（`RoPE` 基频 `250,000`）、`40%` 合成数据配比，`1,920` 张 H100-80G 训练 `21` 天（`9.8T` tokens；分阶段说明中预训练 `10T` + 中期训练 `250B`），支持 `2` 卡 `bf16` 全参数微调（`max_length=1024`、`gradient_accumulation_steps=32`）。
3. [Phi-3.5-MoE-instruct 架构与单卡 H100 QLoRA](#结果-3phi-35-moe-instruct-架构与单卡-h100-qlora)：总参数 `41.9B`（精确 `41,873,153,344`，单 token 活跃 `6.6B`），`32` 层、`hidden_size=4096`、`intermediate_size=6400`、`16` 个专家（每次激活 `2` 个）、最长 `131,072` 上下文；`4`-bit QLoRA（`r=16`、`max_seq_length=512`、有效批大小 `32`）可在 `1` 张 H100 上完成微调。
4. [Phi-3.5-mini-instruct 对话与 Python 代码 QLoRA 微调](#结果-4phi-35-mini-instruct-对话与-python-代码-qlora-微调)：`3.82B` 模型在 `iamtarun/python_code_instructions_18k_alpaca` 上做 `4`-bit NF4 QLoRA（`r=16`、`batch_size=32`、`gradient_accumulation_steps=4`、`3` 个 epoch），完成 `393` 步（`checkpoint-393`），推理生成符合数据集格式的 `sum_of_numbers()` 函数。
5. [Phi-3-mini 三种 4-bit 训练后量化与 QLoRA 损失曲线](#结果-5phi-3-mini-三种-4-bit-训练后量化与-qlora-损失曲线)：支持 `4`-bit BitsAndBytes、Optimum GPTQ（`model_seqlen=2048`）与 AutoAWQ（`q_group_size=128`、`zero_point=True`）；`4`-bit QLoRA（`batch_size=64`、`3` 个 epoch）在 `openassistant-guanaco` 上将训练损失从 step `100` 的 `1.269000` 降至 step `400` 的 `1.162900`，验证损失从 `1.282623` 降至 `1.262569`。

数据来源：所有数字、日志原文、配置字段与截图均出自保留在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)（英文：[`docs/EXPLANATION.md`](docs/EXPLANATION.md)）的原指南（最早提交于 `2026-06-15`，外部参考 [The Kaitchup Phi-4 文章](https://kaitchup.substack.com/p/phi-4-whats-new-and-how-to-fine-tune) 与 [YouTube vLLM 演示](https://youtu.be/PGWnwSxyrfs)）。参数量、量化权重体积、vLLM 显存与吞吐算术以及损失变化均由 [`examples/phi_model_specs.py`](examples/phi_model_specs.py) 离线复算，并由 [`tests/test_offline.py`](tests/test_offline.py) 校验（见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）。

### 结果 1：Phi-4 4-bit Auto-Round GPTQ 量化与 vLLM 吞吐

使用 Intel `AutoRound`（`bits=4`、`group_size=128`、`sym=True`、`nsamples=128`、`iters=256`、`batch_size=8`）量化 `microsoft/phi-4`（`14B`、`bfloat16`）时，单张 `NVIDIA H100 NVL` 显存占用 `25,563 MiB / 95,830 MiB`（`images/3.png`）。使用 vLLM（`Flash Attention` + `MarlinLinearKernel`、`max_model_len=2048`、`gpu_memory_utilization=0.15`）部署 4-bit 模型，在 `12-22` 的记录日志中得到如下显存拆解与吞吐：

```text
INFO 12-22 10:55:34 model_runner.py:1097] Loading model weights took 8.5107 GB
INFO 12-22 10:55:34 worker.py:241] the current vLLM instance can use total_gpu_memory (79.25GiB) x gpu_memory_utilization (0.15) = 11.89GiB
INFO 12-22 10:55:34 worker.py:241] model weights take 8.51GiB; non_torch_memory takes 0.26GiB; PyTorch activation peak memory takes 0.94GiB; the rest of the memory reserved for KV Cache is 2.18GiB.
INFO 12-22 10:55:35 gpu_executor.py:76] # GPU blocks: 715, # CPU blocks: 1310
INFO 12-22 10:55:35 gpu_executor.py:80] Maximum concurrency for 2048 tokens per request: 5.59x
INFO 12-22 10:55:51 model_runner.py:1527] Graph capturing finished in 13 secs, took 0.27 GiB
INFO 12-22 10:55:51 llm_engine.py:446] init engine (profile, create kv cache, warmup model) took 17.27 seconds
Batch size: 7
Total time: 4.4306 seconds
Throughput: 1.58 requests/sec
Total tokens: 1152
Tokens per second: 260.01 tokens/sec
```

<img src="images/1.png" width="900" alt="a100vm 上 Phi-4 4-bit vLLM 引擎启动期间的 nvidia-smi 截图：GPU 0 (NVIDIA A100 80GB PCIe) 占用 11843 MiB / 81920 MiB，其中 vLLM 进程占 11820 MiB，驱动版本 560.35.03，CUDA 12.6。">

| Phi-4 4-bit vLLM 指标 | 记录数值 | 项目内来源 | 条件与边界 |
|---|---|---|---|
| 静态权重估算（`14B`、`4`-bit `sym`、`g=128`） | `7.22 GB`（`6.72 GiB`，`4.125` bpp） | `examples/phi_model_specs.py` | 纯 `4`-bit 权重 + `16`-bit scale 理论值（`BF16` 为 `28.00 GB`） |
| vLLM 实测权重加载 | `8.5107 GB`（`8.51 GiB`） | `docs/EXPLANATION_CN.md` vLLM 日志 | 日志加载的是 `kaitchup/Phi-4-AutoRound-GPTQ-4bit`（`2` 个分片） |
| vLLM 预算 / `nvidia-smi` 进程显存 | `11.89 GiB` / `11,820 MiB`（总计 `11,843 MiB`） | `docs/EXPLANATION_CN.md`、`images/1.png` | 正文口头写 `11GB`；按 `79.25 GiB × 0.15` 划定预算 |
| 批量吞吐（`7` 条中英文提示） | `260.01` tokens/sec（`1.58` req/sec） | `docs/EXPLANATION_CN.md` vLLM 日志 | `104` 输入 + `1048` 输出 = `1152` tokens，耗时 `4.4306` s（`max_tokens=1024`） |

局限：量化代码保存目录为 `phi4-Instruct-AutoRound-GPTQ-4bit`，但实测日志加载的是 `kaitchup/Phi-4-AutoRound-GPTQ-4bit`；Auto-Round 量化本身的总耗时为 `28` 分 `1.0` 秒（`images/4.png` 中 notebook 单元格的计时）。

### 结果 2：Phi-4 架构、训练规模与双卡全参微调

Phi-4 采用 `40` 层 decoder-only Transformer 与全注意力机制（不再沿用 Phi-3-medium 的 `2,048` token 滑动窗口），词表使用 `tiktoken` 共 `100,352` 个 token，上下文长度在中期训练从 `4,096` 扩展到 `16,000` tokens（`RoPE` 基频调整为 `250,000`）。数据配比为 `40%` 合成数据、`20%` 代码、`15%` 网页改写、`15%` 自然网页与 `10%` 定向采集（采用 `13-gram` 与 `7-gram` 去污染），后训练结合 SFT 与基于 Pivotal Token Search（`PTS`）的 DPO。

| Phi-4 维度 | 记录规格 | 项目内来源 |
|---|---|---|
| 架构与上下文 | `14B` 参数、`40` 层、全注意力、`4,096` -> `16,000` tokens、`RoPE` `250,000`、`100,352` 词表 | `docs/EXPLANATION_CN.md` |
| 预训练 / 中期训练规模 | 预训练 `10T` + 中期训练 `250B` tokens；GPU 消耗节记录 `1,920` 张 H100-80G、`21` 天、`9.8T` tokens（`40,320` GPU-days） | `docs/EXPLANATION_CN.md`、`examples/phi_model_specs.py` |
| 双卡全参微调（`accelerate` `MULTI_GPU`） | `2` 进程、`bf16`、梯度检查点、`AdamW` `lr=5e-4`、`batch_size=1`、`gradient_accumulation_steps=32`、`max_length=1024`、`150` epoch、`pad_token_id=100256` | `docs/EXPLANATION_CN.md` |
| 全参微调显存占用（`2× H100 NVL`） | GPU 0 `68,604 MiB`（利用率 `45%`），GPU 1 `75,616 MiB`（利用率 `53%`） | `images/8.png` |

<img src="images/8.png" width="900" alt="h1002gpuvm 上运行双卡 Phi-4 bf16 全参数微调时的 nvidia-smi 截图：GPU 0 占用 68604 MiB、利用率 45%、功耗 272W，GPU 1 占用 75616 MiB、利用率 53%、功耗 293W。">

局限：`docs/EXPLANATION_CN.md` 在私有 CSV（`/root/Phi3.5_20241031_1question.csv`）上展示了 `checkpoint-epoch10` 的推理截图（`images/11.png`），但未记录全参数微调的数值损失表与训练总耗时。

### 结果 3：Phi-3.5-MoE-instruct 架构与单卡 H100 QLoRA

基于 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 列出的 `Phi-3.5-MoE-instruct` `config.json` 字段（`PhiMoEForCausalLM`、`32` 层、`hidden_size=4096`、`intermediate_size=6400`、`32` 个注意力头、`8` 个 KV 头、`16` 个本地专家且每 token 激活 `2` 个、`vocab_size=32064`、`max_position_embeddings=131072` 配 `longrope`、SwiGLU 专家层 `w1`/`w2`/`w3`），[`examples/phi_model_specs.py`](examples/phi_model_specs.py) 精确算出总参数 `41,873,153,344`（`41.87B`，记为 `41.9B`），单 token 活跃参数 `6,640,999,744`（`6.64B`，记为 `6.6B`，占比 `15.86%`）。`bfloat16` 静态权重即需 `83.75 GB`（`77.99 GiB`），超出单张 `80 GB` 显存；4-bit AWQ（`group_size=128`、`4.15625` bpp）将静态权重降至 `21.75 GB`（`20.26 GiB`）。

<img src="images/wx-c70a2cccdf05.webp" width="900" alt="h100vm 上 phi3.5-sft 环境的 nvidia-smi 截图（Mon Aug 26 10:22:05 2024）：1 张 NVIDIA H100 NVL 占用 52565 MiB / 95830 MiB（python 进程 52016 MiB），GPU 利用率 71%，功耗 261W / 400W。">

| 框架或量化方案（`Phi-3.5-MoE-instruct`） | 记录显存（[`images/wx-c70a2cccdf05.webp`](images/wx-c70a2cccdf05.webp)） | 工作负载 | 吞吐 |
|---|---|---|---|
| `Transformers (bfloat16)` | 未记录 | 推理 | 超出单张 `80 GB` GPU |
| `vLLM (bfloat16)` | 未记录 | 推理 | 单张 `80 GB` 无法运行 |
| `Transformers + bitsandbytes (4-bit)` | 未记录 | 推理 | 未记录 |
| `vLLM (AWQ 4-bit)` | 未记录 | 推理 | 未记录 |
| `Transformers + QLoRA (bs=1, lr=1e-4)` | `52,565 MiB`（`1× H100 NVL`） | 微调 | 单张 `H100` / `80 GB` GPU 可运行 |

局限：该截图是 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 在“用 QLoRA，单张 H100 GPU 就能完成。”下方给出的 `nvidia-smi` 输出；四个推理行的显存和吞吐未记录；原文给出了针对 `k_proj`、`q_proj`、`v_proj`、`o_proj`、`gate_proj`、`down_proj`、`up_proj`、`gate`、`w1`、`w2`、`w3` 的 4-bit NF4 QLoRA 配置（`r=16`、`batch_size=1`、`gradient_accumulation_steps=32`、`1` epoch、`max_seq_length=512`，数据集 `timdettmers/openassistant-guanaco`），未附训练损失表。

### 结果 4：Phi-3.5-mini-instruct 对话与 Python 代码 QLoRA 微调

除 `Phi-3.5-MoE-instruct`（`41.9B`）与 `Phi-3.5-vision-instruct`（`4.15B`）外，`docs/EXPLANATION_CN.md` 记录了 `microsoft/Phi-3.5-mini-instruct`（`3.82B`，静态权重 `BF16` 为 `7.64 GB`、4-bit 为 `1.98 GB`）的两套 4-bit NF4 QLoRA（`r=16`、`lora_alpha=16`、`lora_dropout=0.05`、`paged_adamw_8bit`、`lr=1e-4`、`max_seq_length=512`）微调配置。在 `1× NVIDIA H100 NVL` 上跑完的 Python 代码微调中，`images/phi35_sft_gpu.png` 与 `images/phi35_sft_results.png` 记录了峰值显存、训练耗时与损失下降。

| Phi-3.5-mini QLoRA 任务 | 数据集 | 有效批大小 | Epoch 与步数 | 实测结果（`images/phi35_sft_*.png` 与 `docs/EXPLANATION_CN.md`） |
|---|---|---|---|---|
| 通用对话 SFT | `timdettmers/openassistant-guanaco` | `32`（`8 × 4`） | `1` epoch（步数未记录） | 仅保留代码配置，未记录损失表 |
| Python 代码能力 SFT | `iamtarun/python_code_instructions_18k_alpaca`（`10%` 验证集） | `128`（`32 × 4`） | `3` epoch、`393` 步（`1` 小时 `4` 分 `45` 秒） | `1× H100 NVL` 占 `51,923 MiB`；step `25` -> `375` 验证损失 `0.677638` -> `0.304641`；`checkpoint-393` 输出 `sum_of_numbers()` |

<img src="images/phi35_sft_gpu.png" width="900" alt="单张 NVIDIA H100 NVL 运行 Phi-3.5-mini 代码 QLoRA SFT 时的 nvidia-smi 截图：显存占用 51923 MiB / 95830 MiB（python 进程占 51630 MiB），GPU 利用率 98%，功耗 395W。">

<img src="images/phi35_sft_results.png" width="900" alt="Phi-3.5-mini 代码 QLoRA SFT 训练日志截图：共 393 步耗时 1 小时 4 分 45 秒，训练损失从 step 25 的 0.864000 降至 step 375 的 0.299200，验证损失从 0.677638 降至 0.304641。">

局限：加载 `checkpoint-393` 对 `1` 到 `100` 求和提示做推理时（`images/phi35_sft_inference.png`），模型正确输出了 `sum_of_numbers()` 函数，但因采样上限为 `max_length=500`，随后继续生成了一段 Alpaca `Prompt:` 模板。

### 结果 5：Phi-3-mini 三种 4-bit 训练后量化与 QLoRA 损失曲线

[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 梳理了神经网络静态文件与运行时状态、QAT 与 PTQ 的区别，以及 Phi-3-mini 上三种 4-bit 训练后量化代码，并记录了 `microsoft/Phi-3-mini-4k-instruct` 在 `timdettmers/openassistant-guanaco` 上的 4-bit NF4 QLoRA 微调（`r=16`、`lora_alpha=16`、`per_device_train_batch_size=64`、`per_device_eval_batch_size=4`、`lr=1e-4`、`3` epoch、`max_seq_length=512`）。

| 量化 / 微调方式 | 清单目标模型 | 关键配置（`docs/EXPLANATION_CN.md`） | 说明与边界 |
|---|---|---|---|
| BitsAndBytes NF4（`bnb`） | `microsoft/Phi-3-mini-4k-instruct` | `load_in_4bit=True`、`bnb_4bit_quant_type="nf4"`、`bnb_4bit_use_double_quant=True` | 仅权重量化，保存为 `safetensors` |
| Optimum GPTQ | `microsoft/Phi-3-mini-4k-instruct` | `bits=4`（支持 `2`/`3`/`4`/`8`）、`dataset="c4"`、`model_seqlen=2048` | 校准后权重量化，耗时未记录 |
| AutoAWQ | `microsoft/Phi-3-mini-128k-instruct` | `w_bit=4`、`q_group_size=128`、`zero_point=True`、`version="GEMM"`（`4.15625` bpp） | 分组 128 权重量化，耗时未记录 |
| QLoRA SFT（`trl` `SFTTrainer`） | `microsoft/Phi-3-mini-4k-instruct` | `r=16`、`batch_size=64`、`paged_adamw_8bit`、`3` epoch、`eval_steps=100` | 损失记录至 step `400`，见下方原文 |

[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 中的 QLoRA 训练损失原文：

```text
Step	Training Loss	Validation Loss
100	1.269000	1.282623
200	1.170900	1.269450
300	1.165900	1.263883
400	1.162900	1.262569
```

局限：`docs/EXPLANATION_CN.md` 未记录 Phi-3-mini QLoRA 及三种 PTQ 导出所使用的 GPU 型号与耗时。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线单元测试（第 1 步，`16` 项） | 本机；在 Windows 上用 Python `3.13.17` 计时 | 不到 `1` 秒（`3` 次运行，总耗时 `0.31` 到 `0.34` s） | 无 Azure 费用 |
| 参数、显存与日志核算脚本（第 2 步） | 本机；在同一台 Windows 机器上计时 | 不到 `1` 秒（`3` 次运行，`0.09` 到 `0.10` s） | 无 Azure 费用 |
| 量化前下载 `microsoft/phi-4`（`6` 个分片，每片 `4.77` 到 `4.99` GB） | 未记录 | `12` 分 `10` 秒 | 不给价格：未记录硬件 |
| Phi-4 4-bit Auto-Round 量化并保存（一个 notebook 单元格） | `1× NVIDIA H100 NVL`（`95,830 MiB`），主机 `h100vm` | `28` 分 `1.0` 秒：`40` 层量化用 `25` 分 `13` 秒，打包 `lm_head` 用 `2` 分 `11` 秒 | 不给价格：未记录 VM 规格 |
| Phi-4 4-bit vLLM 引擎启动与 `7` 条提示的批推理 | `1× NVIDIA A100 80GB PCIe`（`81,920 MiB`），主机 `a100vm` | 引擎启动 `17.27` 秒；批推理 `4.4306` 秒 | 不给价格：未记录 VM 规格 |
| Phi-4 `bf16` 全参数微调（配置 `150` 个 epoch） | `2× NVIDIA H100 NVL`（单卡 `95,830 MiB`），主机 `h1002gpuvm` | 未记录 | 不给价格：未记录 VM 规格 |
| 用 `checkpoint-epoch10` 做 Phi-4 推理测试 | 主机 `h1002gpuvm` 的 GPU 0（`NVIDIA H100 NVL`） | 未记录 | 不给价格：未记录 VM 规格 |
| Phi-3.5-MoE QLoRA SFT（`1` 个 epoch） | `1× NVIDIA H100 NVL`（`95,830 MiB`），主机 `h100vm` | 未记录 | 不给价格：未记录 VM 规格 |
| Phi-3.5-mini 通用对话 QLoRA SFT（`1` 个 epoch） | 未记录 | 未记录 | 不给价格：未记录硬件 |
| Phi-3.5-mini Python 代码 QLoRA SFT（`3` 个 epoch，`393` 步） | `1× NVIDIA H100 NVL`（`95,830 MiB`），主机 `h100vm` | `1` 小时 `4` 分 `45` 秒 | 不给价格：未记录 VM 规格 |
| 用 `checkpoint-393` 做 Phi-3.5-mini 推理测试 | 未记录 | 未记录 | 不给价格：未记录硬件 |
| Phi-3-mini 三种 4-bit 训练后量化导出（BitsAndBytes、GPTQ、AWQ） | 未记录 | 未记录 | 不给价格：未记录硬件 |
| Phi-3-mini QLoRA SFT（`3` 个 epoch） | 未记录 | 未记录 | 不给价格：未记录硬件 |

数据来源：量化耗时及其拆分来自 [`images/4.png`](images/4.png) 中 notebook 单元格的计时和进度条，下载耗时来自 [`images/2.png`](images/2.png) 的进度条，vLLM 的两个耗时来自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 中 `12-22` 日志的 `init engine (profile, create kv cache, warmup model) took 17.27 seconds` 和 `Total time: 4.4306 seconds` 两行，代码 SFT 的耗时来自 [`images/phi35_sft_results.png`](images/phi35_sft_results.png) 的进度条 `[393/393 1:04:45, Epoch 3/3]`。GPU 型号和主机名来自 `nvidia-smi` 截图 [`images/3.png`](images/3.png)、[`images/1.png`](images/1.png)、[`images/8.png`](images/8.png)、[`images/11.png`](images/11.png)、[`images/wx-c70a2cccdf05.webp`](images/wx-c70a2cccdf05.webp)（`docs/EXPLANATION_CN.md` 把它放在 Phi-3.5-MoE QLoRA 一段下面）和 [`images/phi35_sft_gpu.png`](images/phi35_sft_gpu.png)。两行离线耗时是 2026 年 12 月 8 日把第 1、2 步各运行 3 次测得的。表中没有一行给出目录价：记录里只有 GPU 型号和主机名，没有 Azure VM 规格和区域，所以 Azure Retail Prices API 的价格（Linux 按需付费，2026 年 12 月 8 日读取）用不上。这些数字不含阶段之间的空闲时间、存储和网络费用，也不含各微调清单下载数据集的时间。

## 操作步骤

以下步骤先在任意本地机器上运行离线测试与参数核算脚本，再引导至 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 中保留的 GPU 量化与微调清单。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本目录并运行 `16` 项离线单元测试 | `git clone`、`python -m unittest discover -s tests` | 测试 `< 1` 秒 |
| 2 | 本机 | 复算 Phi-3.5-MoE 参数量、4-bit 显存与日志指标 | `python examples/phi_model_specs.py` | `< 1` 秒 |
| 3 | `1× H100` 或 `A100` `80 GB` GPU（Phi-4 全参微调需 `2× H100`） | 按 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 清单运行量化、vLLM 或 QLoRA | 将目标模型的代码清单保存为本地 `.py` 脚本运行 | Phi-4 Auto-Round 量化：`28` 分 `1.0` 秒；Phi-4 vLLM：初始化 `17.27` s + 批推理 `4.43` s；Phi-3.5-mini 代码 SFT：`1` 小时 `4` 分 `45` 秒（`393` 步）；其余未记录 |

前置条件：

- **离线测试与核算（第 1–2 步）。** Python `3.10` 及以上（仅标准库，无需 GPU、网络或 Azure 账户）。已在 Python `3.13` 上验证通过。
- **GPU 硬件（第 3 步）。** Phi-4 Auto-Round 量化（`25,563 MiB`）、Phi-4 4-bit vLLM 推理（总显存 `11,843 MiB`）、Phi-3.5-MoE QLoRA（[`images/wx-c70a2cccdf05.webp`](images/wx-c70a2cccdf05.webp) 中为 `52,565 MiB`）与 Phi-3.5-mini QLoRA（`51,923 MiB`）需 `1× H100` 或 `A100` `80 GB` GPU；Phi-4 `bf16` 全参数微调需 `2× H100 NVL`（`68,604 MiB` + `75,616 MiB`）。
- **Python 依赖（第 3 步，截至原始记录版本）。** `torch`、`transformers`（Phi-3.5-MoE 记录版本 `4.43.3`）、`accelerate`、`datasets`、`peft`、`trl`、`bitsandbytes`、`auto_round`、`vllm`、`optimum`、`autoawq`、`pandas`、`scikit-learn`。
- **数据集（第 3 步）。** 公开 Hugging Face 数据集 `timdettmers/openassistant-guanaco`、`iamtarun/python_code_instructions_18k_alpaca` 与 `c4`。Phi-4 全参微调清单读取的 `/root/Phi3.5_20241031_1question.csv` 为私有本地文件，不在本仓库中，请替换为包含 `Question,Answer` 列的自有 CSV。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Phi-Model-Family
cd Deep-Learning/Phi-Model-Family

python -m unittest discover -s tests
```

离线测试不依赖 GPU 或网络，结束输出如下：

```text
................
----------------------------------------------------------------------
Ran 16 tests in <n>s

OK
```

### 2. 运行参数、显存与日志核算脚本

```bash
python examples/phi_model_specs.py
```

预期输出（传入 `--json` 可打印结构化 JSON）：

```text
Phi Model Family — Worked Architecture, Memory & Log Checks
Phi-3.5-MoE-instruct: 41,873,153,344 total params (41.87B -> 41.9B), 6,640,999,744 active/token (6.64B -> 6.6B, 15.86%)
Phi-4 (14B) weights:  BF16 28.00 GB (26.08 GiB) | INT4 sym g128 (4.125 bpp) 7.22 GB (6.72 GiB) | logged vLLM weights 8.5107 GB
Phi-3.5-MoE weights:  BF16 83.75 GB (77.99 GiB) | INT4 AWQ g128 (4.15625 bpp) 21.75 GB (20.26 GiB)
Phi-3.5-mini weights: BF16 7.64 GB (7.12 GiB) | INT4 AWQ g128 1.98 GB (1.85 GiB)
Phi-4 vLLM log check: budget 11.89 GiB == sum 11.89 GiB | 104 in + 1048 out = 1152 tokens in 4.4306 s -> 260.01 tokens/sec (1.58 req/sec)
Fine-tuning checks:   Phi-4 data mix 100% | Phi-4 pretrain 40,320 GPU-days | Phi-3 QLoRA step 100->400 val loss 1.282623 -> 1.262569
```

### 3. 运行 GPU 量化、vLLM 推理与微调清单

全部 GPU 代码清单原样保存在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 中：

- **Phi-4 4-bit Auto-Round GPTQ 量化与 vLLM 推理：** 加载 `microsoft/phi-4`，用 `AutoRound(bits=4, group_size=128, sym=True, nsamples=128, iters=256)` 量化并保存为 `format='auto_gptq'`，再通过 `vllm.LLM(..., max_model_len=2048, gpu_memory_utilization=0.15)` 推理；预期日志包含 `Loading model weights took 8.5107 GB` 与 `11.89GiB` 预算（结果 1）。
- **Phi-4 双卡 `bf16` 全参数微调：** 配置 `accelerate`（`distributed_type: MULTI_GPU`、`num_processes: 2`、`mixed_precision: bf16`），将 `/root/Phi3.5_20241031_1question.csv` 替换为自有 CSV，再运行训练及 `checkpoint-epoch10` 推理清单。
- **Phi-3.5-MoE / Phi-3.5-mini / Phi-3-mini 量化与 QLoRA：** 补全顶部导入以及 `compute_dtype = torch.bfloat16` 和 `attn_implementation = "flash_attention_2"`（或 `"sdpa"`），再运行对应的 BitsAndBytes、Optimum GPTQ、AutoAWQ 或 `SFTTrainer` 清单。Phi-3.5-mini 在 `iamtarun/python_code_instructions_18k_alpaca` 上预期运行 `393` 步、step `375` 验证损失约 `0.30`（结果 4）；Phi-3-mini 在 `openassistant-guanaco` 上预期 step `100` 至 `400` 验证损失为 `1.282623` -> `1.262569`（结果 5）。

### 某一步停下来时

| 你看到 | 怎么处理 |
|---|---|
| `Warning: Unable to resolve hostname to a (local) address. Using the loopback address as fallback`（vLLM Gloo 日志） | 启动 vLLM 前设置环境变量 `GLOO_SOCKET_IFNAME` 指定本机网卡名称 |
| `If out-of-memory error occurs during cudagraph capture`（vLLM 日志） | 调低 `gpu_memory_utilization` 或 `max_num_seqs`，或传入 `enforce_eager=True` / `--enforce-eager` |
| 单张 `80 GB` GPU 以 `bfloat16` 加载 `Phi-3.5-MoE-instruct` 报 `OOM`（仅 `bfloat16` 权重就需 `83.75 GB`，见 [`examples/phi_model_specs.py`](examples/phi_model_specs.py)） | 改用 4-bit 量化推理（`AWQ 4-bit` 或 `bitsandbytes 4-bit`）或 4-bit QLoRA（[`images/wx-c70a2cccdf05.webp`](images/wx-c70a2cccdf05.webp) 中 `1× H100 NVL` 占 `52,565 MiB`） |
| 运行微调清单时对 `compute_dtype`、`attn_implementation`、`BitsAndBytesConfig`、`LoraConfig` 或 `SFTTrainer` 报 `NameError` | `docs/EXPLANATION_CN.md` 的代码片段省略了顶部 import 与辅助变量；运行前先导入 `torch`、`datasets`、`transformers`、`peft`、`trl`、`pandas`、`sklearn` 并定义 `compute_dtype` 与 `attn_implementation` |
| 读取 `/root/Phi3.5_20241031_1question.csv` 或 `/root/phi4-Instruct-AutoRound-GPTQ-4bit` 报 `FileNotFoundError` | 将作者环境中的 `/root/...` 路径替换为自有 `Question,Answer` CSV 或本地量化权重目录 |
| Phi-4 全参微调后推理输出乱码或不停止 | 按 `docs/EXPLANATION_CN.md` 推理清单，在推理前重新注册 `additional_special_tokens`（`<|system|>`、`<|user|>`、`<|assistant|>`、`<|endoftext|>`）并调用 `model.resize_token_embeddings(len(tokenizer))` |
