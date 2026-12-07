# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明 `Code-of-Book-Edge-AI/Chapter3-Training-and-Deployment` 中各项检查证明的内容、离线测试的运行方式，以及哪些环节需要 GPU 虚拟机或云端 API。

## 检查项

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 全部 12 个 `.py` 脚本通过 `ast.parse` 语法检查；`3.4.2_vllm_serve_multi_lora.sh` 包含预期的 vLLM 多 LoRA 启动参数；隔离执行的纯函数（`process`、Phi-4 GRPO 三个奖励函数、AI PC `reward_function` 以及 `has_valid_python` 的 AST 路由逻辑）符合源码行为；`samples/` 下全部 6 个样例文件与 `requirements.txt`（10 个依赖包）合法；4 份 `projects/` 副本的说明文档、脚本与 JSONL 精确行数（`850` 条 SFT 训练集、`50` 条验证集、`100` 对 DPO 偏好数据）完整有效；`README.md` 与 `README-CN.md` 的关键数字及测试数与源文件一致 | `torch`、`vllm`、`unsloth`、`bitsandbytes`、`trl`、Hugging Face Hub 或 Azure OpenAI 在本机能否实时运行 |
| 章节 GPU 脚本运行 | 安装 `pip install -r requirements.txt` 后按需运行 §3.1.2 至 §3.6.3 脚本 | 带 NVIDIA GPU 的机器（书中实验使用 Azure A100 80 GB / H100）、Hugging Face 访问权限，并将占位路径替换为本地模型与适配器路径 | 模型能在你的 GPU 上完成加载、微调、合并或多 LoRA 服务挂载 | 除随书样例之外的下游基准准确率 |
| 随书项目副本运行 | 按 [`../projects/`](../projects/AIPC-Agent-Training/) 下 4 个目录的说明执行 | NVIDIA GPU 虚拟机（`AIPC-Agent-Training` 使用 Azure `Standard_NC24ads_A100_v4`，Phi-4 SFT/GRPO 使用 H100）；运行 `AIPC-Agent-Training` 的 GPT-5.2 评审还需 Azure OpenAI 密钥 | 端到端训练与评测流程可在你的环境中执行 | 在更新版本模型快照上得到完全相同的损失值或 GPT-5.2 评分 |

## 离线测试

```bash
python -m unittest discover -s tests -v
```

预期输出：

```text
Ran 19 tests in <n>s

OK
```

全部 19 项测试仅使用 Python 3 标准库，不联网、不使用 GPU，也不调用 Hugging Face 或 Azure 服务。

| 测试类 | 数量 | 断言内容 |
|---|---|---|
| `TestScriptSyntaxAndConfiguration` | 7 | 全部 12 个 `.py` 脚本存在并通过 `ast.parse`；`3.1.2_pretraining_vs_finetuning.py` 对比 `wikitext-2-raw-v1` 上的 `GPT2Config()` 随机初始化与 `flash_attention_2` / `gradient_checkpointing_enable` 微调配置；`3.2.2_sft_phi4_reasoning.py` 的 `process(row)` 将 `reasoning` 包装为 `<think>...</think>` 并对 `microsoft/phi-4` 在 `train[:30000]` 上配置 `r=16` LoRA；`3.2.2_grpo_phi4_reasoning.py` 的三个奖励函数对完整 `<reasoning>/<answer>/<aha>` 样例返回 `[0.5, 0.5, 0.5]`、对 `samples/3.2.2_grpo_expected_output.txt` 返回 `[0.5, 0.5, 0.0]`（标签内共匹配 2 次 `aha`）、对无格式文本返回 `[0.0, 0.0, 0.0]`；`3.3.3_lora_config.py`、`3.3.3_qlora_config.py` 与 `3.3.4_merge_lora_adapter.py` 共用 7 个目标模块（`r=128`、`lora_alpha=32`）、4-bit `nf4` 双量化、`merge_and_unload()` 及修正后的 `device_map` / `torch.bfloat16`；`3.4.2_vllm_serve_multi_lora.sh`、`3.4.2_multi_lora_vllm_offline.py` 与 `3.4.2_multi_lora_openai_client.py` 在 `meta-llama/Meta-Llama-3-8B` 和 `http://localhost:8000/v1` 上对接 `oasst` 与 `xlam`；`3.6.3_flywheel_sft_train.py` 与 `3.6.3_flywheel_dpo_train.py` 保留了对应的 SFT/DPO 超参数 |
| `TestFlywheelPureFunctions` | 3 | 直接导入 `3.6.3_flywheel_grpo_reward_function.py`，验证 `reward_function` 对包含 6 个以上关键词、100–500 字、带结构且无幻觉词的 AI PC 回答返回 `1.0`，对含幻觉词的短服务器回答返回 `0.0`，对 55 字大小写混合命中返回 `0.5`，对超过 800 字的结构化回答返回 `0.55`，且全部 9 个关键词同时出现时关键词分上限截断为 `0.3`；验证 `3.6.3_flywheel_ast_code_validator.py` 的 `has_valid_python` 在无代码块、合法代码块、语法错误代码块及混合代码块下的返回值；执行脚本顶层分支逻辑，确认合法代码进入 `chosen_responses`、非法代码进入 `rejected_responses` |
| `TestSamplesAndRequirements` | 5 | `samples/` 包含全部 6 个文件；`3.2.2_grpo_target_format.txt`、`3.2.2_grpo_test_prompt.txt` 与 `3.2.2_grpo_expected_output.txt` 包含三组闭合标签及 10 条带编号的熊猫种群方程；`3.6.3_sft_data_sample.jsonl` 为 2 行合法的 `prompt`/`completion` JSONL，`3.6.3_sft_training_log.txt` 记录 Epoch 1–3 的损失（训练损失 `1.234` → `0.654`，验证损失 `1.156` → `0.612`）；`3.6.3_dpo_data_sample.json` 包含两轮 `chosen`/`rejected` 对话列表；`requirements.txt` 列出全部 10 个预期依赖包 |
| `TestProjectSnapshots` | 2 | 4 个项目副本目录（`SmolLM-Full-Fine-Tuning`、`LLM-RL-Training-and-Reasoning`、`Multi-LoRA-adapter`、`AIPC-Agent-Training`）均包含非空双语说明、本地图片 `wx-f028292c052b.webp` 及可通过 `ast.parse` 的 `LLM-RL-Training-and-Reasoning/scripts/*.py`；逐行解析 `projects/AIPC-Agent-Training/data/` 下全部 JSONL，断言精确行数（`850` 条训练集、`50` 条验证集、`33` 对风格 DPO、`33` 对反馈 DPO、`34` 对代码 DPO，DPO 合计 `100` 对），并验证 `EXPERIMENT-REPORT.md` 记录了 `2026-03-13` 的 A100 实验结果 |
| `TestEvidenceParity` | 2 | 关键文件数、超参数及实验记录数字（`19`、`12`、`10`、`6`、`4`、`49,152`、`2048`、`252`、`4000`、`30,000`、`10,000`、`72149`、`250`、`128`、`32`、`16`、`500`、`850`、`50`、`33`、`34`、`100`、`1.234`、`0.654`、`2.8`、`4.0`、`5.0`、`25%`、`80`）同时出现在 `README.md` 与 `README-CN.md` 中；两份 README 与两份 `docs/TESTING*.md` 中的 `Ran 19 tests` 与本套件实际发现的测试数量一致 |

## 离线测试未覆盖的范围

- **实时 GPU 训练、量化与权重合并。** 测试不会在 GPU 上运行 `transformers`、`peft`、`bitsandbytes`、`trl` 或 `unsloth`，也不会下载 `gpt2`、`microsoft/phi-4`、`meta-llama/Meta-Llama-3-8B`、`microsoft/Phi-3-mini-4k-instruct` 或 `meta-llama/Llama-3.2-3B-Instruct`。
- **vLLM 多 LoRA 在线服务与 OpenAI HTTP 调用。** `3.4.2_vllm_serve_multi_lora.sh` 与 `3.4.2_multi_lora_openai_client.py` 仅作静态检查，测试不会在 `localhost:8000` 启动 vLLM 服务。
- **训练指标与评审分数。** Phi-4 SFT 的显存与耗时（H100 上 `72149 MiB`、约 `4` 小时）、§3.6.3 SFT 训练日志（`1.234` → `0.654`）以及 `2026-03-13` 在 `Standard_NC24ads_A100_v4` 上测得的 `AIPC-Agent-Training` 三轮评分（纯 GPT-5.2 评审 `2.8/10` 对比混合奖励 `5.0/10`，总耗时约 `80` 分钟）均取自 `samples/` 与 `projects/` 内保存的日志和报告，而非本次单元测试重跑生成。
