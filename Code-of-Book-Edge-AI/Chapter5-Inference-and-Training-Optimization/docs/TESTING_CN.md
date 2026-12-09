# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明 `Code-of-Book-Edge-AI/Chapter5-Inference-and-Training-Optimization` 中各项检查证明的内容、离线测试的运行方式，以及哪些环节需要多卡 GPU 环境。

## 检查项

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 全部 4 个 `.py` 脚本通过 `ast.parse` 语法检查；`5.2.4_distributed_dpo/run.sh` 调用 `deepspeed_dpo.py` 与 `fsdp_qlora_dpo.py`；隔离执行 `5.2.3_peft_lora_rank_stepping.py`（`r=8` -> `r=16`，`lora_alpha=32`）与 `5.2.3_activation_checkpointing.py` 符合代码逻辑；两份分布式 DPO 脚本中的 `process(row)` 均按预期拼装 `prompt`/`chosen`/`rejected` 并追加 `eos_token`；两份 DeepSpeed JSON 配置（或 Git LFS 指针）与修正 `num_processes: 2` 后的 `config_fsdp.yaml` 合法；`notes/5_memory_estimation_formulas.txt` 全部 10 条公式与 `requirements.txt` 9 个包与正文一致；`projects/LLM-Fine-Tuning-and-Alignment/` 保留 Part 5 与 Part 8 关键记录；`README.md` 与 `README-CN.md` 的关键数字、文件链接与测试数和源文件一致 | `deepspeed`、`accelerate`、`bitsandbytes`、`flash-attn` 或 `Qwen/Qwen2.5-72B-Instruct` 在你的 GPU 机器上能否实时跑通 |
| §5.2.3 单机显存优化片段 | 安装 `pip install -r requirements.txt` 后嵌入已有模型训练脚本执行 | 带 NVIDIA GPU 且装有 `torch`、`transformers`、`peft`、`deepspeed` 的主机 | LoRA 秩递增、梯度检查点与 DeepSpeed ZeRO-3 CPU offload 可在真实模型上初始化 | 任意模型架构下的最终精度或确切显存降幅 |
| §5.2.4 分布式 DPO 脚本 | `cd 5.2.4_distributed_dpo && deepspeed deepspeed_dpo.py` 或 `accelerate launch --config_file config_fsdp.yaml fsdp_qlora_dpo.py` | 多卡 NVIDIA GPU 虚拟机（书中实验使用 Azure A100 80 GB / H100，见[全书配套代码目录的 README](../../README-CN.md)；Part 8 DeepSpeed 运行于 `h1002gpu`）、可访问 Hugging Face 下载 `Qwen/Qwen2.5-72B-Instruct` 与 `mlabonne/orpo-dpo-mix-40k`，以及预先训练好的本地 SFT LoRA 适配器（`./adapter/` 或 `./SFT_LoRA/`） | 4-bit QLoRA 分布式 DPO 步骤可在你的 GPU 上运行并更新适配器权重 | 超过 `max_steps=10` 后的收敛质量，或未修改的 FSDP 混合 `fp16`/`bf16` 配置的数值稳定性 |

## 离线测试

```bash
python -m unittest discover -s tests -v
```

预期输出：

```text
Ran 16 tests in <n>s

OK
```

全部 16 项测试仅使用 Python 3 标准库，不联网、不使用 GPU，也不访问 Hugging Face。

| 测试类 | 数量 | 断言内容 |
|---|---|---|
| `TestScriptSyntaxAndPureLogic` | 5 | 全部 4 个 `.py` 脚本存在并通过 `ast.parse`；`5.2.4_distributed_dpo/run.sh` 启动 `deepspeed_dpo.py` 与 `fsdp_qlora_dpo.py`；在桩 `peft` 模块下执行 `5.2.3_peft_lora_rank_stepping.py`，验证两次 `LoraConfig`（`r=8` 增至 `r=16`，`lora_alpha=32`，`target_modules=["q_proj", "v_proj"]`）；执行 `5.2.3_activation_checkpointing.py` 验证调用 `model.gradient_checkpointing_enable()`；核验 `deepspeed_dpo.py` 与 `fsdp_qlora_dpo.py` 的关键超参数，并隔离执行两者的 `process(row)` 校验 `prompt`、`chosen`、`rejected` 与 `eos_token` 拼接 |
| `TestConfigsAndFormulas` | 5 | `5.2.3_deepspeed_zero3_offload.json` 与 `5.2.4_distributed_dpo/deepspeed_config.json` 为合法 JSON（或合法 Git LFS 指针）且包含预期的 Stage 3、CPU offload、通信桶与批大小配置；`5.2.4_distributed_dpo/config_fsdp.yaml` 已修正 `num_processes: 2` 且符合 YAML 缩进与冒号空格规范；`notes/5_memory_estimation_formulas.txt` 包含 §5.1 与 §5.3 共 10 条公式，并核验 `70.6B * 2 = 141.2B` 字节（换算为 `131.50 GiB`，原文写 `122.5GiB`）；`requirements.txt` 列出预期的 9 个依赖包 |
| `TestProjectSnapshotIntegrity` | 3 | `projects/LLM-Fine-Tuning-and-Alignment/` 包含双语完整说明文件、头部 `2026-09` 快照标注及原始目录链接；Part 8 保留 8 × H100 `640 GB` 显存账、`adapter_config.json`、`842289128` 字节适配器大小、DeepSpeed 第 2 步日志（`loss: 0.6914`）及 FSDP 第 2 步日志（`43,802` 样本、`210,534,400` 可训练参数、`loss: 0.6931`、`3.37s/it`、`logits/rejected: nan`）；Part 5 保留 4 种 LoRA 合并与量化策略 PPL（`3.55`、`3.60`、`3.88`、`4.33`）及单卡 H100 Mistral-7B GaLore 实验数据（`7,241,732,096` 参数、`22.5 GB` / `30 GB` / `35 GB` / `87 GB`、`0.825400`、`0.71`） |
| `TestEvidenceParity` | 3 | §5.1、§5.2.3、§5.2.4、§5.3 及副本中的关键数字在 `README.md` 与 `README-CN.md` 中一致出现；两份 README 与两份测试文档中的徽章及 `Ran 16 tests` 行与实际发现的 16 项测试一致；全部 9 个随书清单文件、`requirements.txt` 与 `projects/LLM-Fine-Tuning-and-Alignment/` 在磁盘上真实存在且被双语 README 完整链接 |

## 离线测试未覆盖的范围

- **实时 GPU 训练与多卡通信。** 离线测试不执行 CUDA 算子、FlashAttention 2、DeepSpeed ZeRO-3 通信桶或 PyTorch FSDP 参数分片。
- **模型、适配器与数据集下载。** 测试不拉取 `Qwen/Qwen2.5-72B-Instruct`、`mlabonne/orpo-dpo-mix-40k` 或本地 SFT LoRA 适配器（`./adapter/` / `./SFT_LoRA/`）。
- **端到端收敛与数值稳定性。** Part 5 的 PPL 与 GaLore 结果以及 Part 8 的第 2 步训练日志来自随书 `2026-09` 快照；`fsdp_qlora_dpo.py` 中未修改的精度配置冲突（`torch.float16` 与 `config_fsdp.yaml` 的 `fp16` 对比 `DPOConfig` 的 `bf16=True, fp16=False`）仅作静态核验与记录。
