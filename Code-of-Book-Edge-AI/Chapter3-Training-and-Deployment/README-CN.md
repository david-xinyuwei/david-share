# 第3章 边缘侧模型训练与部署

[![书籍](https://img.shields.io/badge/book-Chapter%203%20%C2%B7%20China%20Machine%20Press%202026-0078D4)](../README-CN.md)
[![模型](https://img.shields.io/badge/models-Phi--4%20%C2%B7%20Llama--3--8B%20%C2%B7%20Llama--3.2--3B%20%C2%B7%20SmolLM-0078D4)](#实现效果)
[![方法](https://img.shields.io/badge/methods-SFT%20%C2%B7%20GRPO%20%C2%B7%20LoRA%20%C2%B7%20QLoRA%20%C2%B7%20DPO-0078D4)](#实现效果)
[![提交日期](https://img.shields.io/badge/committed-2026--09--18-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/offline%20tests-19%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

在边缘场景中训练与部署小语言模型，需要在有限显存下把模型初始化、参数高效适配器、强化学习奖励与多适配器服务串成闭环。本目录收录[《边缘侧AI小模型训练、优化与部署》](../README-CN.md)（机械工业出版社，2026）第 3 章（边缘侧模型训练与部署）的全部随书代码、样例文件与项目快照：19 个随书文件（12 个 Python 脚本、1 个 Shell 脚本与 `samples/` 下 6 个样例）、[`requirements.txt`](requirements.txt)（10 个依赖包）以及 `projects/` 下 4 个完整项目副本。这些代码和历史快照回答 5 个问题：

1. 预训练与微调在权重初始化和显存配置上有哪些核心差异（§3.1.2），随书 `SmolLM-Full-Fine-Tuning` 副本记录了哪些数据集及全量微调 / DPO 参数？
2. §3.2.2 的 SFT 与 GRPO 流程如何为 `microsoft/phi-4` 注入 `<think>` 与 `<reasoning>/<answer>/<aha>` 推理格式，记录了怎样的资源开销与输出？
3. §3.3.3 与 §3.3.4 为 LoRA、4-bit QLoRA 及合并独立权重指定了哪些目标模块、量化参数与合并步骤？
4. §3.4.2 如何在 vLLM 中按请求切换多个 LoRA 适配器（包括离线批量推理与 OpenAI 兼容 HTTP 接口）？
5. §3.6.3 的 SFT → GRPO → DPO 训练飞轮如何对 AI PC 回答打分并用 AST 过滤代码偏好对，`AIPC-Agent-Training` 的三轮实测得到了什么分数？

核实后的结论见[实现效果](#实现效果)，小节对照表与印刷版勘误见[书中代码清单与项目快照](#书中代码清单与项目快照)，复现命令见[操作步骤](#操作步骤)，离线测试覆盖边界见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

开始之前要知道 4 点：

- **日期与版本（截至 2026 年 9 月 18 日）。** 本章目录首次提交于 2026-09-18（副本页眉标注 2026-09），`AIPC-Agent-Training` 三轮实验报告记录日期为 2026-03-13。§3.1.2、§3.2.2 GRPO、§3.3 与 §3.4 的具体运行日期、Azure 区域与墙钟耗时未记录。[`requirements.txt`](requirements.txt) 列出 10 个未锁定版本号的依赖包；[`projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md`](projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md) 记录的环境为 Python 3.11、PyTorch 2.10.0、Transformers 4.57.6 与 TRL 0.26.1。
- **硬件与离线边界。** 书中实验在 Azure GPU VM（NVIDIA A100 80 GB / H100）上完成。运行 19 项离线测试仅需 Python 3 标准库，无需 GPU、网络、Hugging Face 或 Azure 访问权限。
- **代码片段与占位路径。** [`3.3.3_lora_config.py`](3.3.3_lora_config.py)、[`3.3.3_qlora_config.py`](3.3.3_qlora_config.py)、[`3.3.4_merge_lora_adapter.py`](3.3.4_merge_lora_adapter.py) 与 [`3.4.2_vllm_serve_multi_lora.sh`](3.4.2_vllm_serve_multi_lora.sh) 包含占位模型或适配器路径；[`3.6.3_flywheel_sft_train.py`](3.6.3_flywheel_sft_train.py)、[`3.6.3_flywheel_dpo_train.py`](3.6.3_flywheel_dpo_train.py) 以及 [`3.6.3_flywheel_ast_code_validator.py`](3.6.3_flywheel_ast_code_validator.py) 顶层调用语句依赖外部传入变量（完整可运行脚本在 [`projects/AIPC-Agent-Training/`](projects/AIPC-Agent-Training/) 中）。
- **已修正印刷勘误与副本缺陷。** [`3.3.3_qlora_config.py`](3.3.3_qlora_config.py) 补全了印刷版截断的闭合括号与 `get_peft_model` 调用；[`3.3.4_merge_lora_adapter.py`](3.3.4_merge_lora_adapter.py) 将印刷笔误 `dvice_map` / `torch.bfloat10` 修正为 `device_map` / `torch.bfloat16`；[`3.2.2_sft_phi4_reasoning.py`](3.2.2_sft_phi4_reasoning.py) 与 [`3.2.2_grpo_phi4_reasoning.py`](3.2.2_grpo_phi4_reasoning.py) 合并了书中分步代码。`projects/` 副本中保留未改的已知缺陷在下文对应结果中逐一注明。

## 实现效果

按工作的先后顺序，5 个结果：

1. [预训练与微调差异及 SmolLM 全量微调快照](#结果-1预训练与微调差异及-smollm-全量微调快照)：[`3.1.2_pretraining_vs_finetuning.py`](3.1.2_pretraining_vs_finetuning.py) 对比了 `wikitext-2-raw-v1` 上的 `GPT2Config()` 随机初始化与 `flash_attention_2` 微调；[`projects/SmolLM-Full-Fine-Tuning/`](projects/SmolLM-Full-Fine-Tuning/) 记录了 `HuggingFaceTB/SmolLM-135M`（词表 49,152、上下文 2048、语料 252B tokens）的 4000 步 SFT（`learning_rate=2e-5`，batch 32 × 2）与 4000 步 DPO（`learning_rate=1e-7`，`beta=0.1`）。
2. [Phi-4 的 SFT 与 GRPO 推理格式训练](#结果-2phi-4-的-sft-与-grpo-推理格式训练)：§3.2.2 SFT 为 `microsoft/phi-4` 新增 2 个标记（`<think>`、`</think>`），在 30,000 条样本上训练 LoRA（`r=16`、`max_seq_length=1024`），H100 显存占用约 72149 MiB、耗时约 4 小时；§3.2.2 GRPO 用 Unsloth 4-bit 在 10,000 条样本上训练（`max_steps=250`、`num_generations=6`、3 个 0.5 分奖励），输出 [`samples/3.2.2_grpo_expected_output.txt`](samples/3.2.2_grpo_expected_output.txt) 中的 10 个熊猫方程。
3. [LoRA、QLoRA 配置与适配器权重合并](#结果-3loraqlora-配置与适配器权重合并)：§3.3.3 在 7 个模块（4 个注意力 + 3 个 FFN）配置 `r=128`、`lora_alpha=32`，QLoRA 叠加 `torch.bfloat16` 计算的 4-bit `nf4` 双量化；§3.3.4 以 `torch.bfloat16` 加载并通过 `merge_and_unload()` 合并保存。
4. [vLLM 离线与在线多 LoRA 适配器切换](#结果-4vllm-离线与在线多-lora-适配器切换)：§3.4.2 在 `meta-llama/Meta-Llama-3-8B`（`max_lora_rank=16`、`http://localhost:8000/v1`）上挂载 `oasst`（ID 1、`temperature=0.7`、`top_p=0.9`）与 `xlam`（ID 2、`temperature=0.0`、`max_tokens=500`）；[`projects/Multi-LoRA-adapter/`](projects/Multi-LoRA-adapter/) 扩展为 `Qwen/Qwen3-4B-Base` 上的 4 个适配器（`max_lora_rank=32`、`max_model_len=2048`）。
5. [AI PC 训练飞轮纯函数验证与三轮 GRPO 实测](#结果-5ai-pc-训练飞轮纯函数验证与三轮-grpo-实测)：§3.6.3 纯 Python 奖励函数按 9 个 AI PC 关键词、100–500 字长度、结构标记与 6 个幻觉词打分（满分 1.0），`ast.parse` 筛选合法 Python 代码；[`samples/3.6.3_sft_training_log.txt`](samples/3.6.3_sft_training_log.txt) 记录 3 个 Epoch 的 SFT 损失由 1.234 降至 0.654；2026-03-13 A100 实验（[`projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md`](projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md)，850 条 SFT 训练、50 条验证、100 对 DPO，总计约 80 分钟）显示纯 GPT-5.2 评审将 V1.4 退化至 2.8/10（-12.5%），混合奖励则将 V1.4 从 4.0/10 提升至 5.0/10（+25%）。

数据来源：脚本结构、纯函数行为、样例格式与 JSONL 行数来自对 2026-09-18 提交的 19 个随书文件与 4 个 `projects/` 副本的静态检查和离线执行，由 [`tests/test_offline.py`](tests/test_offline.py) 校验并记录于 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)；Phi-4 SFT 显存与耗时取自 [`projects/LLM-RL-Training-and-Reasoning/README.md`](projects/LLM-RL-Training-and-Reasoning/README.md)；SmolLM 配置取自 [`projects/SmolLM-Full-Fine-Tuning/readme.md`](projects/SmolLM-Full-Fine-Tuning/readme.md)；多 LoRA 扩展说明取自 [`projects/Multi-LoRA-adapter/readme.md`](projects/Multi-LoRA-adapter/readme.md)；训练飞轮三轮评分与耗时取自 2026-03-13 实测报告 [`projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md`](projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md)。

### 结果 1：预训练与微调差异及 SmolLM 全量微调快照

[`3.1.2_pretraining_vs_finetuning.py`](3.1.2_pretraining_vs_finetuning.py) 对比了语言建模的随机初始化与加载预训练权重并开启 FlashAttention-2、梯度检查点的做法；[`projects/SmolLM-Full-Fine-Tuning/`](projects/SmolLM-Full-Fine-Tuning/) 给出 `HuggingFaceTB/SmolLM-135M` 的完整全量 SFT 与 DPO 代码。

| 阶段或配置项 | §3.1.2 脚本（`3.1.2_pretraining_vs_finetuning.py`） | 随书副本（`projects/SmolLM-Full-Fine-Tuning/`） |
|---|---|---|
| 基础模型与语料 | `GPT2LMHeadModel(GPT2Config())` 搭配 `wikitext`（`wikitext-2-raw-v1`）与 `"gpt2"` 分词器 | `HuggingFaceTB/SmolLM-135M`（词表 49,152、上下文 2048；252B 语料含 Cosmopedia v2 28B、FineWeb-Edu 220B、Python-Edu 4B；135M/360M 训练 600B tokens，1.7B 训练 1T tokens） |
| 微调配置 | `AutoModelForCausalLM.from_pretrained("gpt2", attn_implementation="flash_attention_2", device_map={"": 0})` 并启用 `gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant': True})` | 基于 `HuggingFaceH4/ultrachat_200k`（`train_sft`、`test_sft[:5%]`）做 SFT：`per_device_train_batch_size=32`、`gradient_accumulation_steps=2`、`learning_rate=2e-5`、`max_steps=4000`、`max_seq_length=2048` |
| 偏好对齐 | 本脚本未包含 | 基于 `HuggingFaceH4/ultrafeedback_binarized`（`train_prefs`、`test_prefs`）做 DPO，`ref_model="./sft_smollm_135M/checkpoint-500"`、`learning_rate=1e-7`、`beta=0.1`、`max_steps=4000` |

边界：[`projects/SmolLM-Full-Fine-Tuning/readme.md`](projects/SmolLM-Full-Fine-Tuning/readme.md) 的 DPO 预处理代码存在已知错误（`row["chosen"] = formatted_chat` 与 `row["rejected"] = formatted_chat` 写入相同字符串），这与该页记录的损失停在 `0.693100`（约 `log 2`）且奖励准确率与差值均为 `0` 的现象相符。该副本的 `1.png`、`2.png`、`5.png`、`6.png` 指向外部 GitHub URL，本地仅保存 `images/wx-f028292c052b.webp`。

### 结果 2：Phi-4 的 SFT 与 GRPO 推理格式训练

§3.2.2 使用 `cognitivecomputations/dolphin-r1`（`reasoning-deepseek`）在 `microsoft/phi-4` 上实现 SFT 与 GRPO 两条推理格式训练路径，完整说明与日志保存在 [`projects/LLM-RL-Training-and-Reasoning/`](projects/LLM-RL-Training-and-Reasoning/)。

| 对比维度 | §3.2.2 SFT（`3.2.2_sft_phi4_reasoning.py`） | §3.2.2 GRPO（`3.2.2_grpo_phi4_reasoning.py`） |
|---|---|---|
| 模型加载与 LoRA | 以 `torch.bfloat16` 加载 `microsoft/phi-4`，新增 2 个特殊标记（`<think>`、`</think>`）并调用 `resize_token_embeddings`；LoRA `r=16`、`lora_alpha=16`、`lora_dropout=0.05`，覆盖 7 个模块并保存 `modules_to_save=["lm_head", "embed_tokens"]` | Unsloth `FastLanguageModel` 4-bit 加载（`load_in_4bit=True`、`fast_inference=True`、`gpu_memory_utilization=0.6`），`lora_rank=16`、`lora_alpha=16`、`random_state=3407`，覆盖 7 个模块 |
| 数据集与超参数 | `train[:30000]` 按 `test_size=0.1` 拆分为 27,000 训练 / 3,000 测试；`per_device_train_batch_size=16`、`gradient_accumulation_steps=4`、`learning_rate=1e-5`、`num_train_epochs=1`、`max_seq_length=1024`、`save_steps=200` | `train[:10000]` 将 `messages` 重命名为 `prompt`；`use_vllm=True`、`optim="paged_adamw_8bit"`、`per_device_train_batch_size=2`、`gradient_accumulation_steps=4`、`num_generations=6`、`learning_rate=1e-6`、`max_prompt_length=256`、`max_completion_length=512`、`max_steps=250` |
| 记录开销与输出 | 单卡 NVIDIA H100 显存占用约 72149 MiB、训练约 4 小时（副本加载 `checkpoint-422`）；`process(row)` 用 `<think>...</think>` 包裹推理链 | 3 个 0.5 分奖励函数（`very_loose_format_reward_func`、`strict_format_reward_func`、`aha_reward_func`）；测试题（[`samples/3.2.2_grpo_test_prompt.txt`](samples/3.2.2_grpo_test_prompt.txt)）生成 [`samples/3.2.2_grpo_expected_output.txt`](samples/3.2.2_grpo_expected_output.txt) 中的 10 条熊猫方程 |

[`samples/3.2.2_grpo_expected_output.txt`](samples/3.2.2_grpo_expected_output.txt) 摘录（测试提问 `Make 10 possible equations to compute the number of pandas in China`）：

```text
<reasoning>
模型提供了一系列影响中国熊猫数量的因素，从不同的视角构建了10个可能的方程，包括基础种群模型、逻辑增长模型、保护效应模型、栖息地变化模型、疾病捕食模型、迁徙模型、人类影响模型、气候变化模型、遗传多样性模型及综合模型。
</reasoning>
<answer>
1.基础种群模型: P(t) = P0 +(B - D) × t
...
10.综合模型: P(t) = P0 +(B - D + C - H - P_d - P_c + M - H_i - C_c + G) × t
</answer>
<aha>
No no no, this is my real answer: 中国熊猫的实际数量并非简单通过方程计算，而是由野外调查、保护机构的长期监测与统计研究得出的。这些数据定期更新，并基于实地调查而非理论公式。
</aha>
```

边界：用 [`3.2.2_grpo_phi4_reasoning.py`](3.2.2_grpo_phi4_reasoning.py) 中的三个奖励函数离线评测 [`samples/3.2.2_grpo_expected_output.txt`](samples/3.2.2_grpo_expected_output.txt)，得分为 `[0.5, 0.5, 0.0]`；其中 `aha_reward_func` 要求 `\baha\b` 恰好匹配 3 次（2 个标签加 1 个正文词），而保存的样例文本仅出现 `<aha>` 与 `</aha>`（2 次）。本目录未记录 250 步 GRPO 的墙钟耗时。

### 结果 3：LoRA、QLoRA 配置与适配器权重合并

§3.3.3 与 §3.3.4 给出 LoRA、4-bit QLoRA 的标准目标模块配置以及部署前的权重合并步骤。

| 脚本 | 核实后的配置 | 输出或印刷版修正 |
|---|---|---|
| [`3.3.3_lora_config.py`](3.3.3_lora_config.py) | `LoraConfig(r=128, lora_alpha=32, lora_dropout=0.0, bias="none")`，覆盖 7 个模块（`q_proj`、`k_proj`、`v_proj`、`o_proj`、`gate_proj`、`up_proj`、`down_proj`） | 用 `get_peft_model` 包装 `AutoModelForCausalLM.from_pretrained("model_name")` 并调用 `model.train()` |
| [`3.3.3_qlora_config.py`](3.3.3_qlora_config.py) | `BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_use_double_quant=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16)` 叠加同组 7 模块 `LoraConfig(r=128, lora_alpha=32)` | 补全印刷版截断的闭合括号与 `get_peft_model(model, lora_config)` |
| [`3.3.4_merge_lora_adapter.py`](3.3.4_merge_lora_adapter.py) | 以 `device_map="auto"` 和 `torch_dtype=torch.bfloat16` 加载 `"base_model_path"`，并用 `PeftModel.from_pretrained` 加载 `"lora_adapter_path"` | 调用 `model.merge_and_unload()` 并通过 `merged_model.save_pretrained("merged_model_path")` 保存；修正印刷笔误 `dvice_map` 与 `torch.bfloat10` |

边界：三个脚本均保留占位路径（`"model_name"`、`"base_model_path"`、`"lora_adapter_path"`、`"merged_model_path"`），目录内未保存独立显存基准数据；运行前需替换为本地路径或 Hugging Face 模型 ID。

### 结果 4：vLLM 离线与在线多 LoRA 适配器切换

§3.4.2 展示 vLLM 在单份基础模型显存常驻的前提下按请求路由不同 LoRA 适配器，[`projects/Multi-LoRA-adapter/`](projects/Multi-LoRA-adapter/) 进一步补充了 4 适配器与模板实践。

| 服务模式 | 文件 | 基础模型、适配器与采样参数 |
|---|---|---|
| 离线批量推理（§3.4.2） | [`3.4.2_multi_lora_vllm_offline.py`](3.4.2_multi_lora_vllm_offline.py) | `meta-llama/Meta-Llama-3-8B`（`enable_lora=True`、`max_lora_rank=16`）；`LoRARequest("oasst", 1, ...)`（`kaitchup/Meta-Llama-3-8B-oasst-Adapter`，`temperature=0.7`、`top_p=0.9`、`max_tokens=500`）与 `LoRARequest("xlam", 2, ...)`（`kaitchup/Meta-Llama-3-8B-xLAM-Adapter`，`temperature=0.0`、`max_tokens=500`） |
| HTTP 服务 + OpenAI 客户端（§3.4.2） | [`3.4.2_vllm_serve_multi_lora.sh`](3.4.2_vllm_serve_multi_lora.sh)、[`3.4.2_multi_lora_openai_client.py`](3.4.2_multi_lora_openai_client.py) | `vllm serve meta-llama/Meta-Llama-3-8B --enable-lora --lora-modules oasst={oasst_lora_path} xlam={xlam_lora_path}`；`OpenAI(api_key="EMPTY", base_url="http://localhost:8000/v1")` 按 `model="oasst"` 与 `model="xlam"` 路由（`max_tokens=500`） |
| 4 适配器扩展副本（§3.4） | [`projects/Multi-LoRA-adapter/readme.md`](projects/Multi-LoRA-adapter/readme.md) | `Qwen/Qwen3-4B-Base`（`max_lora_rank=32`、`max_model_len=2048`）挂载 4 个适配器（`oasst`、`xlam`、`enfr`、`enja`），附可选 Jinja 聊天模板、QLoRA `bitsandbytes` 启动参数及 6 条排障表 |

边界：§3.4.2 与 [`projects/Multi-LoRA-adapter/`](projects/Multi-LoRA-adapter/) 均未保存实测 tokens/sec 或 TTFT 表格（副本将各适配器压测列为后续步骤）；运行 [`3.4.2_vllm_serve_multi_lora.sh`](3.4.2_vllm_serve_multi_lora.sh) 前需将 `{oasst_lora_path}` 与 `{xlam_lora_path}` 替换为本地适配器目录。

### 结果 5：AI PC 训练飞轮纯函数验证与三轮 GRPO 实测

§3.6.3 给出 SFT → GRPO → DPO 训练飞轮核心片段（`3.6.3_flywheel_sft_train.py`：`microsoft/Phi-3-mini-4k-instruct`，3 个 Epoch，batch 4 × 4，`learning_rate=2e-5`；`3.6.3_flywheel_dpo_train.py`：`learning_rate=1e-7`，`beta=0.1`，5 个 Epoch，batch 2 × 4）、两个离线可验证的纯 Python 评分/校验脚本，以及 [`projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md`](projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md) 中 2026-03-13 在 Azure `Standard_NC24ads_A100_v4`（NVIDIA A100 80 GB PCIe）上针对 `meta-llama/Llama-3.2-3B-Instruct` 的完整实验（850 条 SFT 训练、50 条验证、33 对风格 + 33 对反馈 + 34 对代码 = 100 对 DPO，总耗时约 80 分钟：SFT 15 分钟、混合 GRPO 55 分钟、三轮 DPO 各 2 分钟、评测 5 分钟）。

- **纯 Python GRPO 奖励函数（[`3.6.3_flywheel_grpo_reward_function.py`](3.6.3_flywheel_grpo_reward_function.py)）。** 总分区间 `0.0` 至 `1.0`：9 个 AI PC 关键词按大小写不敏感匹配，每命中 1 个加 `0.05`（上限 `+0.3`）；长度 100–500 字加 `+0.2`（50–99 字或 501–800 字加 `+0.1`）；含分点或序号结构加 `+0.2`；不含 6 个服务器/数据中心幻觉词加 `+0.3`。
- **AST 代码偏好筛选器（[`3.6.3_flywheel_ast_code_validator.py`](3.6.3_flywheel_ast_code_validator.py)）。** 用正则提取 `` ```python ... ``` `` 代码块并经 `ast.parse` 校验，至少包含 1 个合法代码块则归入 `chosen_responses`，否则归入 `rejected_responses`。

[`samples/3.6.3_sft_training_log.txt`](samples/3.6.3_sft_training_log.txt) 原文日志：

```text
🚀 Starting SFT Training...
[Epoch 1/3] Loss: 1.234 | Eval Loss: 1.156
[Epoch 2/3] Loss: 0.876 | Eval Loss: 0.823
[Epoch 3/3] Loss: 0.654 | Eval Loss: 0.612
✅ Training complete. Model saved to checkpoints/aipc_sft_v1
```

2026-03-13 `meta-llama/Llama-3.2-3B-Instruct` 三轮 GRPO 奖励实验对比（8 道评测题由 GPT-5.2 评分，来源 [`projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md`](projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md)）：

| 轮次（2026-03-13 A100 实测） | GRPO 奖励设计 | 最终 V1.4 的 GPT-5.2 评分 | 相对基线模型变化 |
|---|---|---|---|
| 第 1 轮 | 纯规则奖励（均值 `0.50-0.55`、标准差 `0.08-0.12`、loss 约 0） | N/A（GRPO 饱和失败） | N/A |
| 第 2 轮 | 纯 GPT-5.2 评审（`(score - 5) / 5`，均值 `-0.50`） | `2.8/10`（对比第 2 轮表内基线 `3.2/10`） | `-12.5%`（性能退化） |
| 第 3 轮 | 混合奖励（规则 `0..0.5` + GPT `(score - 3) / 14`，均值 `+0.22`、`frac_reward_zero_std` `0%`、奖励 `0.230` → `0.266`） | `5.0/10`（8 题平均对比基线 `4.0/10`） | `+25%`（`+1.0` 分） |

边界：`projects/AIPC-Agent-Training/README.md` 目录树中列出的 `logs/` 文件夹未随副本打包，且该副本 README 中一处 `LlamaForCausalLM` JSON 配置块上方标题误标为 `Phi-3-mini-4k-instruct`。在 8 道评测题中，V1.4 在 IT 运维类问题上得分上升（AD 账号重置、CPU 排查、AI PC 对比均 `+3`），但在 `Deploy 7B model locally` 上下降 `-3`。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| §3.1.2 GPT-2 预训练与微调对比；§3.3.3 LoRA / QLoRA；§3.3.4 适配器合并 | 未记录 | 未记录 | 无价格：VM 规格未记录 |
| `SmolLM-Full-Fine-Tuning` 副本：`HuggingFaceTB/SmolLM-135M` 全量 SFT 4000 步，再做 DPO 4000 步 | 未记录：副本没有写 GPU 型号和 VM 规格 | 未记录 | 无价格：VM 规格未记录 |
| §3.2.2 Phi-4 SFT：LoRA，27,000 条训练数据，1 个 Epoch | 1 块 NVIDIA H100；这次训练的 VM 规格未记录 | 约 4 小时 | 无价格：VM 规格未记录 |
| §3.2.2 Phi-4 GRPO：Unsloth 4-bit，10,000 条数据，250 步 | 未记录 | 未记录 | 无价格：VM 规格未记录 |
| `LLM-RL-Training-and-Reasoning` 副本的 `scripts/`：在 `Qwen2.5-Coder-7B` 上训练嵌入式 C++ 代码生成，先做 SFT，再做 50 步 GRPO | NVIDIA H100 80GB；VM 规格未记录 | SFT 44 秒，GRPO 333 秒，合计约 6 分钟 | 无价格：VM 规格未记录 |
| §3.4.2 vLLM 多 LoRA 服务：`meta-llama/Meta-Llama-3-8B`，以及 `Qwen/Qwen3-4B-Base` 上的 4 适配器副本 | 未记录 | 未记录：没有启动耗时、tokens/sec 或 TTFT | 无价格：VM 规格未记录 |
| `AIPC-Agent-Training` 数据准备：850 条训练数据、50 条验证数据、100 对 DPO 数据 | 未记录 | 未记录 | 无价格：运行位置未记录 |
| `AIPC-Agent-Training` 2026-03-13 的 SFT：850 条样本，3 个 Epoch | Azure `Standard_NC24ads_A100_v4`，NVIDIA A100 80GB PCIe | 15 分钟 | 0.92 美元（East US） |
| `AIPC-Agent-Training` GRPO 第 1 轮（纯规则奖励）和第 2 轮（纯 GPT-5.2 评审） | Azure `Standard_NC24ads_A100_v4`，NVIDIA A100 80GB PCIe | 未记录 | 每小时 3.673 美元（East US） |
| `AIPC-Agent-Training` GRPO 第 3 轮，混合奖励：200 条提示词，2 个 Epoch | Azure `Standard_NC24ads_A100_v4`，NVIDIA A100 80GB PCIe | 55 分钟 | 3.37 美元（East US） |
| `AIPC-Agent-Training` 三轮 DPO：风格 33 对、反馈 33 对、代码 34 对，每轮 3 个 Epoch | Azure `Standard_NC24ads_A100_v4`，NVIDIA A100 80GB PCIe | 每轮 2 分钟，共 6 分钟 | 0.37 美元（East US） |
| `AIPC-Agent-Training` 评测：8 道题 × 2 个模型，由 GPT-5.2 评分 | Azure `Standard_NC24ads_A100_v4`；评审模型为 Azure OpenAI 上的 GPT-5.2 | 5 分钟 | 虚拟机 0.31 美元（East US）；GPT-5.2 的 token 用量未记录 |
| 离线测试（第 1 步） | 本机；实测环境为 Windows、Python 3.13.17 | 不到 1 秒：`Ran 19 tests in 0.037s`，墙钟时间 0.16 秒 | 无 Azure 费用 |

数据来源：[`projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md`](projects/AIPC-Agent-Training/EXPERIMENT-REPORT.md) 的页眉写明虚拟机是 Azure `Standard_NC24ads_A100_v4`，“Timing (A100 80GB)”表给出 `AIPC-Agent-Training` 各阶段的耗时；[`projects/AIPC-Agent-Training/README.md`](projects/AIPC-Agent-Training/README.md) 写明该项目的所有实验都在这台虚拟机上完成。`AIPC-Agent-Training` 有耗时的四个阶段合计 81 分钟，报告把总耗时写成约 80 分钟；按目录价共 4.96 美元（各行分别四舍五入，四行费用相加为 4.97 美元）。Phi-4 SFT 的耗时和嵌入式 C++ 训练的耗时写在 [`projects/LLM-RL-Training-and-Reasoning/README.md`](projects/LLM-RL-Training-and-Reasoning/README.md) 的“Phi-4 Thinks as DeepSeek-R1”和“Training results”两节，这两节写了 GPU 型号，没有写 Azure VM 规格。其他阶段在本目录没有留下日志、Notebook 输出或写明的耗时。离线测试的耗时是 2026 年 12 月 8 日运行第 1 步命令时测得的。价格取自 Azure Retail Prices API 的目录价（Linux 按需付费，2026 年 12 月 8 日读取）；报告没有写 Azure 区域，表中按 East US 计算，`Standard_NC24ads_A100_v4` 每小时 3.673 美元。表中不含存储、网络、虚拟机空闲时间和 GPT-5.2 评审消耗的 Azure OpenAI token，本目录没有记录这些费用。

## 书中代码清单与项目快照

全部 19 个随书代码与样例文件均保持印刷版文件名与路径不变：

| 章节 | 文件 | 说明 |
|---|---|---|
| 3.1.2 | [`3.1.2_pretraining_vs_finetuning.py`](3.1.2_pretraining_vs_finetuning.py) | 预训练（随机初始化）与微调（加载预训练权重）的关键差异 |
| 3.2.2 | [`3.2.2_sft_phi4_reasoning.py`](3.2.2_sft_phi4_reasoning.py) | 用 dolphin-r1 数据集 + LoRA 对 Phi-4 做 SFT 推理能力训练 |
| 3.2.2 | [`3.2.2_grpo_phi4_reasoning.py`](3.2.2_grpo_phi4_reasoning.py) | Unsloth + TRL GRPOTrainer，用三个格式奖励函数训练 Phi-4 |
| 3.2.2 | [`samples/3.2.2_grpo_target_format.txt`](samples/3.2.2_grpo_target_format.txt) | GRPO 训练要求模型遵循的输出结构 |
| 3.2.2 | [`samples/3.2.2_grpo_test_prompt.txt`](samples/3.2.2_grpo_test_prompt.txt) | 训练后测试泛化推理的提问 |
| 3.2.2 | [`samples/3.2.2_grpo_expected_output.txt`](samples/3.2.2_grpo_expected_output.txt) | GRPO 训练后 Phi-4 的实际输出 |
| 3.3.3 | [`3.3.3_lora_config.py`](3.3.3_lora_config.py) | LoRA 目标模块配置 |
| 3.3.3 | [`3.3.3_qlora_config.py`](3.3.3_qlora_config.py) | QLoRA：bitsandbytes 4-bit 量化 + LoRA 配置 |
| 3.3.4 | [`3.3.4_merge_lora_adapter.py`](3.3.4_merge_lora_adapter.py) | 把 LoRA 适配器合并回基础模型并保存 |
| 3.4.2 | [`3.4.2_multi_lora_vllm_offline.py`](3.4.2_multi_lora_vllm_offline.py) | vLLM 离线推理中按请求切换多个 LoRA 适配器 |
| 3.4.2 | [`3.4.2_vllm_serve_multi_lora.sh`](3.4.2_vllm_serve_multi_lora.sh) | vLLM 服务同时挂载多个 LoRA 适配器 |
| 3.4.2 | [`3.4.2_multi_lora_openai_client.py`](3.4.2_multi_lora_openai_client.py) | 用 OpenAI 兼容接口请求不同适配器 |
| 3.6.3 | [`samples/3.6.3_sft_data_sample.jsonl`](samples/3.6.3_sft_data_sample.jsonl) | 训练飞轮 SFT 阶段数据格式示例 |
| 3.6.3 | [`3.6.3_flywheel_sft_train.py`](3.6.3_flywheel_sft_train.py) | AI PC 领域 SFT 训练核心配置 |
| 3.6.3 | [`samples/3.6.3_sft_training_log.txt`](samples/3.6.3_sft_training_log.txt) | SFT 训练日志（实际输出） |
| 3.6.3 | [`3.6.3_flywheel_grpo_reward_function.py`](3.6.3_flywheel_grpo_reward_function.py) | AI PC Expert 奖励函数（关键词/长度/结构/无幻觉） |
| 3.6.3 | [`samples/3.6.3_dpo_data_sample.json`](samples/3.6.3_dpo_data_sample.json) | DPO 偏好数据格式示例（V1.2 风格优化） |
| 3.6.3 | [`3.6.3_flywheel_ast_code_validator.py`](3.6.3_flywheel_ast_code_validator.py) | 用 AST 校验代码块语法，自动划分 chosen / rejected |
| 3.6.3 | [`3.6.3_flywheel_dpo_train.py`](3.6.3_flywheel_dpo_train.py) | DPO 训练配置（极小学习率防止灾难性遗忘） |

以下目录是书中引用或本章代码所出自的 `david-share` 项目的快照（截至 2026-09），含完整脚本、Notebook 与说明；图片链接指向原目录：

| 目录 | 对应章节 | 内容 | 原始位置 |
|---|---|---|---|
| [`projects/SmolLM-Full-Fine-Tuning/`](projects/SmolLM-Full-Fine-Tuning/) | §3.1.2 | 书中引用：本小节完整代码 | [`Deep-Learning/SmolLM-Full-Fine-Tuning`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/LLM-Fine-Tuning-and-Alignment/SmolLM-Full-Fine-Tuning) |
| [`projects/LLM-RL-Training-and-Reasoning/`](projects/LLM-RL-Training-and-Reasoning/) | §3.2.2 | SFT + GRPO 训练 Phi-4 推理能力的完整代码与训练日志（书中 SLM-DeepSeek-R1 链接的现行目录） | [`Deep-Learning/LLM-RL-Training-and-Reasoning`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/LLM-RL-Training-and-Reasoning) |
| [`projects/Multi-LoRA-adapter/`](projects/Multi-LoRA-adapter/) | §3.4 | vLLM 多 LoRA 适配器完整示例 | [`Deep-Learning/Multi-LoRA-adapter`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/LLM-Fine-Tuning-and-Alignment/Multi-LoRA-adapter) |
| [`projects/AIPC-Agent-Training/`](projects/AIPC-Agent-Training/) | §3.6 | 训练飞轮 SFT → GRPO → DPO 全部脚本与数据样例（书中引用） | [`Deep-Learning/AIPC-Agent-Training`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/AIPC-Agent-Training) |

与印刷版的差异说明：

- §3.3.3 [`3.3.3_qlora_config.py`](3.3.3_qlora_config.py)：书中代码块在 `target_modules` 后截断，此处补全了闭合括号与 `get_peft_model` 装配语句（已标注“补充”）。
- §3.3.4 [`3.3.4_merge_lora_adapter.py`](3.3.4_merge_lora_adapter.py)：书中 `dvice_map` / `torch.bfloat10` 为笔误，已改为 `device_map` / `torch.bfloat16`。
- §3.2.2：SFT 与 GRPO 两段代码在书中分步展示，此处各合并为一个可直接运行的脚本，并补上分步展示时省略的 import。

## 操作步骤

按以下步骤先在本地运行离线测试套件，再按需在 GPU 机器上复现章节脚本或随书项目副本。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本地机器 | 拉取本章目录并运行 19 项离线单元测试 | `git clone`、`python -m unittest discover -s tests -v` | 数秒 |
| 2 | NVIDIA GPU 虚拟机 | 安装 10 个 Python 依赖包 | `pip install -r requirements.txt` | 未记录 |
| 3 | NVIDIA GPU 虚拟机 | 运行 §3.1.2 至 §3.4.2 的训练、合并或 vLLM 多 LoRA 服务脚本 | `python 3.2.2_sft_phi4_reasoning.py`、`python 3.2.2_grpo_phi4_reasoning.py` 或 `bash 3.4.2_vllm_serve_multi_lora.sh` | §3.2.2 Phi-4 SFT 在 H100 上约 4 小时；其余未记录 |
| 4 | NVIDIA GPU 虚拟机（可选） | 在 `projects/AIPC-Agent-Training/` 中运行完整 SFT → GRPO → DPO 飞轮 | `python train_sft_aipc.py`，随后运行 `python l5_hybrid_pipeline.py`（或依次运行 `train_grpo_aipc.py` → `train_dpo_style.py`） | A100 80 GB 共约 80 分钟（SFT 15 分钟、混合 GRPO 55 分钟、DPO 共 6 分钟、评测 5 分钟） |

前置条件：

- **离线检查（步骤 1）。** 仅需 Python 3 标准库，无需 GPU、网络、Hugging Face 令牌或 Azure 订阅。
- **章节 GPU 脚本（步骤 2 与步骤 3）。** 带 NVIDIA GPU 的虚拟机（书中实验使用 Azure A100 80 GB / H100；§3.2.2 Phi-4 SFT 在 H100 上约占用 72149 MiB 显存），能访问 Hugging Face Hub（`meta-llama/Meta-Llama-3-8B` 需先申请访问权限），并将 `3.3.3_*`、`3.3.4_*` 与 `3.4.2_vllm_serve_multi_lora.sh` 中的占位路径替换为本地路径。
- **AI PC 训练飞轮副本（步骤 4）。** Azure `Standard_NC24ads_A100_v4`（NVIDIA A100 80 GB PCIe）或同级 GPU 虚拟机，环境为 Python 3.11、PyTorch 2.10.0、Transformers 4.57.6、TRL 0.26.1，具备 `meta-llama/Llama-3.2-3B-Instruct` 访问权限；运行含 GPT-5.2 混合评审的 `l5_hybrid_pipeline.py` 还需配置 `AZURE_OPENAI_API_KEY` 与 `AZURE_OPENAI_ENDPOINT`。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book-Edge-AI/Chapter3-Training-and-Deployment
cd Code-of-Book-Edge-AI/Chapter3-Training-and-Deployment
python -m unittest discover -s tests -v
```

最后一条命令无需 GPU 或网络，预期以如下输出结束：

```text
Ran 19 tests in <n>s

OK
```

### 2. 安装 GPU 依赖并运行章节脚本

```bash
pip install -r requirements.txt
python 3.1.2_pretraining_vs_finetuning.py
python 3.2.2_sft_phi4_reasoning.py
python 3.2.2_grpo_phi4_reasoning.py
```

运行 §3.4.2 多 LoRA 在线服务前，先通过 `huggingface_hub.snapshot_download` 下载两个适配器，将 [`3.4.2_vllm_serve_multi_lora.sh`](3.4.2_vllm_serve_multi_lora.sh) 中的 `{oasst_lora_path}` 与 `{xlam_lora_path}` 替换为本地目录，再启动服务并运行 [`3.4.2_multi_lora_openai_client.py`](3.4.2_multi_lora_openai_client.py)：

```bash
bash 3.4.2_vllm_serve_multi_lora.sh
python 3.4.2_multi_lora_openai_client.py
```

§3.2.2 GRPO 在 [`samples/3.2.2_grpo_test_prompt.txt`](samples/3.2.2_grpo_test_prompt.txt) 上的推理输出遵循 [`samples/3.2.2_grpo_target_format.txt`](samples/3.2.2_grpo_target_format.txt) 的 `<reasoning>...</reasoning>`、`<answer>...</answer>`、`<aha>...</aha>` 三段结构，详见结果 2。

### 3. 运行随书项目副本

如需运行完整的 §3.6.3 SFT → GRPO → DPO 训练飞轮而非印刷版核心片段，请进入 [`projects/AIPC-Agent-Training/`](projects/AIPC-Agent-Training/) 执行：

```bash
cd projects/AIPC-Agent-Training
python train_sft_aipc.py --model_name_or_path meta-llama/Llama-3.2-3B-Instruct \
    --train_file data/aipc_sft_train.jsonl --val_file data/aipc_sft_val.jsonl \
    --output_dir checkpoints/aipc_sft_v1 --report_to none
python l5_hybrid_pipeline.py
```

SFT 脚本打印 3 个 Epoch 的训练进度，结束后输出：

```text
✅ Training complete. Model saved to checkpoints/aipc_sft_v1
```

其余三个副本按 [`projects/SmolLM-Full-Fine-Tuning/readme.md`](projects/SmolLM-Full-Fine-Tuning/readme.md)、[`projects/LLM-RL-Training-and-Reasoning/README.md`](projects/LLM-RL-Training-and-Reasoning/README.md) 与 [`projects/Multi-LoRA-adapter/readme.md`](projects/Multi-LoRA-adapter/readme.md) 中的步骤执行。

### 某一步停下来时

| 看到的现象 | 处理方式 |
|---|---|
| 运行 `3.6.3_flywheel_*.py` 报 `NameError`（缺少 `train_dataset`、`format_instruction`、`model`、`ref_model`、`dpo_dataset` 或 `response`） | 根目录这些文件是随书核心片段；请运行 [`projects/AIPC-Agent-Training/`](projects/AIPC-Agent-Training/) 内的完整脚本（`train_sft_aipc.py`、`train_grpo_aipc.py`、`train_dpo_style.py`、`generate_feedback_v1.4.py`），或仅导入 `reward_function` / `has_valid_python` |
| 加载 `"model_name"`、`"base_model_path"`、`"lora_adapter_path"` 或 `{oasst_lora_path}` 时报 `OSError` / `HFValidationError` | 将 `3.3.3_*`、`3.3.4_*` 和 `3.4.2_vllm_serve_multi_lora.sh` 中的占位字符串替换为真实的 Hugging Face 模型 ID 或本地检查点路径 |
| [`3.2.2_sft_phi4_reasoning.py`](3.2.2_sft_phi4_reasoning.py) 报 `TypeError: unexpected keyword argument 'evaluation_strategy'`（或 `max_seq_length`、`tokenizer`） | 较新版本 `transformers` / `trl` 已将这些参数改名为 `eval_strategy`、`max_length` 和 `processing_class`；对齐依赖版本或在本地副本中更新参数名 |
| §3.2.2 SFT（H100 约占 72149 MiB）或 §3.4.2 多 LoRA 服务报 `CUDA out of memory` | 调小 `per_device_train_batch_size`、改用 4-bit QLoRA（`3.3.3_qlora_config.py`），或在 vLLM 中减少同时挂载的适配器数量并调低 `max_lora_rank` |
| vLLM 多 LoRA 服务调用了错误适配器或维度不匹配（[`projects/Multi-LoRA-adapter/`](projects/Multi-LoRA-adapter/)） | 确认 OpenAI 客户端的 `model` 名称与 `--lora-modules` 注册名一致，适配器权重仅保留 LoRA A/B 矩阵，且与当前基础模型版本匹配 |
| [`projects/AIPC-Agent-Training/convert_checkpoint.py`](projects/AIPC-Agent-Training/convert_checkpoint.py) 报 `FileNotFoundError: No .safetensors, .bin, or .pt files found in checkpoint directory!` | 先运行 `train_sft_aipc.py` 生成 `checkpoints/aipc_sft_v1` 权重，再运行 GRPO（`train_grpo_aipc.py` 默认设置 `HF_HUB_OFFLINE=1`）或权重转换 |
| [`projects/AIPC-Agent-Training/`](projects/AIPC-Agent-Training/) 中 GRPO 报批大小错误或负奖励导致退化 | 确保 `per_device_train_batch_size` 能被 `num_generations`（`train_grpo_aipc.py` 中为 `4`）整除；3B 小模型优先使用以 `3/10` 为锚点的混合奖励（`l5_hybrid_pipeline.py`），避免纯 GPT-5.2 评审 |

许可证：MIT（[`../../LICENSE`](../../LICENSE)）。
