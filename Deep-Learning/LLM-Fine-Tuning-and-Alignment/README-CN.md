# LLM 微调与对齐：SFT、LoRA、QLoRA、GaLore、DPO、Multi-LoRA 服务与知识蒸馏

[![领域：Deep Learning](https://img.shields.io/badge/%E9%A2%86%E5%9F%9F-Deep%20Learning-0078D4)](../README.MD)
[![章节：10 章 + 完整指南](https://img.shields.io/badge/%E7%AB%A0%E8%8A%82-10%20%E7%AB%A0%20%2B%20%E5%AE%8C%E6%95%B4%E6%8C%87%E5%8D%97-0078D4)](#目的)
[![硬件：A100 · H100 · CPU](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-A100%20%C2%B7%20H100%20%C2%B7%20CPU-0078D4)](#实现效果)
[![日期：2024--06 至 2025--05](https://img.shields.io/badge/%E6%97%A5%E6%9C%9F-2024--06%20%E8%87%B3%202025--05-0078D4)](#实现效果)
[![离线测试：19 项 unittest](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-19%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

要把预训练大语言模型适配到具体业务，工程上需要连续做出多组权衡：选择训练方法、控制显存、做偏好对齐、规划多适配器推理，以及落到边缘端格式。本专题汇总了 8 部分完整技术指南（[docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)）和 2026-12-07 并入本目录的 10 个实战章节。本目录及其中 3 个子目录被《边缘侧AI小模型训练、优化与部署》（机械工业出版社，2026 年；配套代码位于 [Code-of-Book-Edge-AI](../../Code-of-Book-Edge-AI/) 第 2、3、5 章）引用，目录与文件路径均原样保留。本专题回答 8 个问题：

1. SFT 超参、7 种微调方法（SFT、ReFT、RLHF、DPO、PPO、RLAIF、TPO）、QLoRA 适配器合并策略以及 GaLore 全量微调如何影响显存与困惑度？见 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) Part 1–5。
2. DPO 与 PPO 在偏好对齐效果和显存开销上有什么差别？DeepSpeed ZeRO-3 与 Accelerate FSDP 如何跑通 72B QLoRA DPO？见 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) Part 6–8。
3. 小模型全量 SFT / DPO（`SmolLM-135M`）与单卡 H100 上 Unsloth 全量微调 8B–14B 模型表现如何？见 [SmolLM-Full-Fine-Tuning](SmolLM-Full-Fine-Tuning/) 和 [Unsloth-Full-SFT](Unsloth-Full-SFT/)。
4. Axolotl（合并后 vLLM 与 Hugging Face Transformers 推理对比）和 LLaMA-Factory LoRA+ 实测效果如何？DenseMixer 如何缓解硬 Top-K MoE 微调的零梯度路由问题？见 [Fine-Tuning-Tools-Axolotl-LLaMA-Factory](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/) 和 [DenseMixer-Better-MoE-Fine-Tuning](DenseMixer-Better-MoE-Fine-Tuning/)。
5. vLLM 多 LoRA 并发服务的吞吐、延迟、显存与领域专化效果如何？何时需要 Jinja 聊天模板？见 [EXAONE-Multi-LoRA-on-Azure](EXAONE-Multi-LoRA-on-Azure/) 和 [Multi-LoRA-adapter](Multi-LoRA-adapter/)。
6. 在 Azure OpenAI 上如何用人设合成数据并迭代批大小与样本量，完成端到端 SFT？见 [4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/)。
7. 针对领域 RAG 做句向量双塔模型对比学习微调，能把 Top-k 召回率和 MRR 提高多少？见 [Fine-Tuning-Sentence-Embeddings](Fine-Tuning-Sentence-Embeddings/)。
8. 在 CPU 上用 `llama.cpp` 动态加载 FP16 GGUF LoRA 适配器对速度和困惑度有什么权衡？教师-学生知识蒸馏与量化、剪枝、SFT 相比有什么特点？见 [GGUF-LoRA](GGUF-LoRA/) 和 [Knowledge-Distillation](Knowledge-Distillation/)。

各项实测数字与汇总表见[实现效果](#实现效果)，代码检出、离线测试与可运行流程见[操作步骤](#操作步骤)，8 部分完整原理解析见 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)，19 项离线测试覆盖范围见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

<img src="images/ext_10.png" width="900" alt="双栏对比图，标题为 Fine-Tuning: Reinforcement Learning vs. Supervised Learning。左侧展示强化学习闭环：Agent 输出 Action 作用于 Environment，再返回 State 和 Reward 给 Agent。右侧展示监督微调闭环：Model 输出 Prediction，经 Comparison with Label 计算 Loss 和 Gradient 回传 Model。">

图里画的是在线强化学习对齐与监督微调（及离线偏好优化）的结构差异：左侧强化学习由智能体与环境持续交互，依据返回状态和奖励更新策略；右侧监督微调直接对比模型预测与标注目标或静态偏好对，通过损失和梯度更新参数。该图出自 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) Part 3，为作者原创对比图。

开始之前要知道 4 点：

- **日期与目录合并。** 日志内记录的实测日期跨越 `2024-06-30`（Axolotl Phi-3-mini）、`2025-04-19`（Unsloth 8B/14B 全量 SFT）与 `2025-05-15`（LLaMA-Factory LoRA+）；主指南和其余 8 个章节正文未记录运行日期（公开仓库历史首次提交为 `2026-06-15`，10 个子章节于 `2026-12-07` 原样并入本目录）。
- **书中引用路径不变。** 《边缘侧AI小模型训练、优化与部署》（2026 年）引用了本专题（`Code-of-Book-Edge-AI/Chapter5-Inference-and-Training-Optimization/`）及 3 个并入章节（第 2 章引用 `4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice`，第 3 章引用 `SmolLM-Full-Fine-Tuning` 与 `Multi-LoRA-adapter`）。各子章节文件名与正文内容均保持原样，只有 Fine-Tuning-Tools-Axolotl-LLaMA-Factory 里一个被截断的标题在 2026-12-09 补全（“数据”改为“数据并行（DP）”）。
- **时点版本、预览状态与许可。** 文中版本对应各次实测日期（`vllm 0.15.1`、`transformers 4.57.6` / `5.1.0`、`Unsloth 2025.3.19`、`torch 2.6.0+cu124`）。写作时 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) Part 2 中的 Azure OpenAI DPO 处于预览阶段，[4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) 微调的是 GPT-3.5 与 GPT-4o。`EXAONE-3.5-2.4B-Instruct` 采用非商用协议 EXAONE AI Model License 1.1 - NC。
- **离线测试与 Git LFS。** 执行 `python -m unittest discover -s tests -v` 可在无 GPU、无网络环境下跑完 19 项标准库测试。章节图片与 [Fine-Tuning-Sentence-Embeddings/rag_compare_report.csv](Fine-Tuning-Sentence-Embeddings/rag_compare_report.csv)（70,328 字节）由 Git LFS 托管，读取二进制或完整 CSV 前需先执行 `git lfs pull`。

## 实现效果

按工作的先后顺序，8 个结果：

1. [SFT 超参、QLoRA 合并策略与 GaLore 全量微调](#结果-1sft-超参qlora-合并策略与-galore-全量微调)：不合并的 4-bit QLoRA + 16-bit 适配器困惑度为 `3.55`，优于合并 16-bit（`3.60`）、合并后 AWQ 4-bit（`3.88`）和合并后 BnB 4-bit（`4.33`）；GaLore 对 Mistral-7B（`7,241,732,096` 可训练参数）做全量微调时，`galore_adamw_8bit_layerwise` 仅占 `~22.5` GB，rank `1024` 峰值 `87` GB 未 OOM。
2. [DPO 与 PPO 偏好对齐对比及 72B 分布式 DPO](#结果-2dpo-与-ppo-偏好对齐对比及-72b-分布式-dpo)：在 TÜLU 2 13B 与 `14` 个偏好数据集上，PPO 在数学任务领先 DPO 最高 `2.5` 个百分点、通用任务领先 `1.2` 分（整体 `0.7` 分），高质量偏好数据带来最高 `8%` 提升；8 × H100（`640` GB）做 70B DPO 仅策略与参考模型权重就占 `280` GB（`43.75%`），`Qwen2.5-72B-Instruct` QLoRA DPO（`210,534,400` 可训练参数，`43,802` 条样本）在 DeepSpeed ZeRO-3（`loss 0.6914`）与 Accelerate FSDP（`loss 0.6931`，`3.37s/it`）均已跑通。
3. [SmolLM 全量 SFT 与单卡 H100 Unsloth 8B–14B 全量微调](#结果-3smollm-全量-sft-与单卡-h100-unsloth-8b14b-全量微调)：`SmolLM-135M` 全量 SFT 与 DPO 日志记录训练损失 `0.693100`、验证损失 `0.693147`；2025 年 4 月 19 日在单卡 `NC40ads_H100_v5`（`93.016` GB）上用 Unsloth `2025.3.19` 跑 `939,343` 条样本（`14,676` 步），`Llama-3.1-8B` 显存占 `58%`（`55485MiB`，`24.44s/it`），14B `phi-4`（`14,659,507,200` 参数，`100.00%`）显存占 `96%`（`91839MiB`，`58.87s/it`）。
4. [Axolotl、LLaMA-Factory LoRA+ 与 DenseMixer MoE 微调](#结果-4axolotlllama-factory-lora-与-densemixer-moe-微调)：Axolotl 微调 `Phi-3-mini-4k-instruct` 后，合并 BF16 走 vLLM 达到 `219.90` tokens/s（`11.48` s），高于 HF Transformers 合并 BF16（`43.47` tokens/s，`45.78` s）和动态加载 BnB 适配器（`20.87` tokens/s，`95.35` s）；LLaMA-Factory LoRA+（`20,971,520` 可训练参数，`0.2605%`，2025 年 5 月 15 日跑 `222` 步）耗时 `246.2454` s，`train_loss 0.7428`；DenseMixer 将梯度回传给全部 `32` 个专家（含 `gpt-oss-20b` Top-4 路由中 `28` 个未选中专家），在 `Standard_NC24ads_A100_v4` A/B 测试中验证损失低于基线。
5. [vLLM Multi-LoRA 服务实测与聊天模板路由](#结果-5vllm-multi-lora-服务实测与聊天模板路由)：在 `NC40ads_H100_v5` 上用 `vLLM 0.15.1` 加载 4 个 rank `32` 的 `EXAONE-3.5-2.4B-Instruct` 适配器（各 `43.99M` 参数、`168` MB、`80` 条样本，训练 `90` 步耗时 `142.3s`–`144.8s`，损失降至 `0.025`–`0.033`），串行吞吐 `208.5`–`210.6` tok/s（TTFT `12.9ms`，基座 `346.3` tok/s / `11.6ms`），5 模型并发 `170.0`–`180.9` tok/s 且 `0` 错误，`140` 次请求前缀缓存命中率 `73.2%`；常驻适配器切换延迟 `≈0`，不强制依赖聊天模板。
6. [Azure OpenAI 合成数据四步端到端 SFT](#结果-6azure-openai-合成数据四步端到端-sft)：从 `argilla/FinePersonas-v0.1`（2,100 万 / `21` million 条人设）出发，用 GPT-4o 合成问答并将 GPT-3.5 SFT 从 `100` 条（批大小 `1`）扩至 `500` 条（5 轮、批大小 `12`），人工一致性评分达到 `95%`（结构 `100%`、内容 `90%`、细节 `95%`、风格 `100%`）；GPT-4o SFT 参考任务 `229,000` tokens（批大小 `12`）耗时 `41` 分钟。
7. [领域 RAG 句向量模型对比微调](#结果-7领域-rag-句向量模型对比微调)：在 `shawhin/ai-job-embedding-finetuning`（`102` 条测试查询、`800` 篇文档 `corpus.jsonl` 候选池）上微调 `all-distilroberta-v1` 后，`Hit@1` 从 `0.275` 升至 `0.598`（`+32` pp），`Hit@3` 从 `0.392` 升至 `0.775`（`+38` pp），`Hit@10` 从 `0.529` 升至 `0.892`（`+36` pp），`MRR@10` 从 `0.351` 升至 `0.694`（`+0.34`）。
8. [CPU GGUF LoRA 动态加载与知识蒸馏](#结果-8cpu-gguf-lora-动态加载与知识蒸馏)：将 `q4_0` `Llama-3.2-3B-Instruct` 基座与 FP16 GGUF LoRA 分开转换并动态加载，困惑度仅比合并 GGUF 高 `3%`，4-bit 量化使基座 CPU 速度从 `10.93` 升至 `34.26` tokens/sec，`24` 线程 `llama-cli` 动态加载 FP16 LoRA 生成速度为 `28.81` tokens/sec（加载耗时 `710.04` ms）；`20` 轮 TensorFlow 知识蒸馏示例将损失从 `1.1607104539871216` 降至 `0.16305921971797943`，学生模型准确率 `0.78`。

数据来源：结果 1 与 2 来自从原根 README 原样移入的 8 部分指南 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)；结果 3 至 8 来自 2026-12-07 并入本目录的 10 个子章节——[SmolLM-Full-Fine-Tuning](SmolLM-Full-Fine-Tuning/)、[Unsloth-Full-SFT](Unsloth-Full-SFT/)（2025 年 4 月 19 日在 `NC40ads_H100_v5` 记录）、[Fine-Tuning-Tools-Axolotl-LLaMA-Factory](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/)（2024 年 6 月 30 日与 2025 年 5 月 15 日在 `NC40ads_H100_v5` 记录）、[DenseMixer-Better-MoE-Fine-Tuning](DenseMixer-Better-MoE-Fine-Tuning/)（`Standard_NC24ads_A100_v4`）、[EXAONE-Multi-LoRA-on-Azure](EXAONE-Multi-LoRA-on-Azure/)（`NC40ads_H100_v5`，含 [EXAONE-Multi-LoRA-on-Azure/data](EXAONE-Multi-LoRA-on-Azure/data/) 下 4 份训练 JSONL）、[Multi-LoRA-adapter](Multi-LoRA-adapter/)、[4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/)（Azure OpenAI Service）、[Fine-Tuning-Sentence-Embeddings](Fine-Tuning-Sentence-Embeddings/)（含 [corpus.jsonl](Fine-Tuning-Sentence-Embeddings/corpus.jsonl) 与 [rag_compare_report.csv](Fine-Tuning-Sentence-Embeddings/rag_compare_report.csv)）、[GGUF-LoRA](GGUF-LoRA/)（`Standard_NC24ads_A100_v4` 与 CPU `llama.cpp`）和 [Knowledge-Distillation](Knowledge-Distillation/)。所有核心数字和数据文件均由 [docs/TESTING_CN.md](docs/TESTING_CN.md) 离线核对。

### 结果 1：SFT 超参、QLoRA 合并策略与 GaLore 全量微调

[docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) Part 1–4 拆解了 SFT 批大小、填充与截断（`padding=True`、`truncation=True`）、warmup 比例、`adamw_torch` / `adamw_8bit` / `paged_adamw_8bit` 优化器选择、Base 与 Instruct 模型微调代码（`Meta-Llama-3.1-8B` 与 `Meta-Llama-3.1-8B-Instruct` 在 `timdettmers/openassistant-guanaco` 上对比），并给出 SFT、ReFT、RLHF、DPO、PPO、RLAIF、TPO 7 种方法的总表。Part 5 对比了 4 种 QLoRA 合并策略以及单卡 H100 上 `Mistral-7B`（`7,241,732,096` 可训练参数）的 5 组 GaLore 全量微调实验：

| QLoRA 合并策略（[docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) Part 5） | 精度组合 | 困惑度（PPL） | 工程建议 |
|---|---|---:|---|
| 不合并适配器 | 4-bit 基座 + 16-bit 适配器 | 3.55 | 困惑度最低，需单独管理适配器文件 |
| 合并但不量化 | 合并为 16-bit 权重 | 3.60 | 接近不合并效果，需 16-bit 显存 |
| 合并后 AWQ 量化 | 合并 → 16-bit → AWQ 4-bit | 3.88 | 单文件部署简洁，精度小幅下降 |
| 合并后 BnB 量化 | 合并 → bitsandbytes 4-bit | 4.33 | 不推荐，退化至接近微调前水平 |

在 `Mistral-7B` GaLore 实验中，`galore_adamw_8bit_layerwise` 显存约 `~22.5` GB（24 GB 消费卡可运行），`galore_adamw_8bit` 在 rank 128 约 `~30` GB、rank 512 约 `~35` GB，rank `1024` 峰值 `87` GB 未出现 OOM；第 5 组实验（`BS=128`、`lr=1e-6`、`galore_adamw`、rank `1024`、`weight_decay=0.05`、`warmup_ratio=0.2`）收敛最佳且避免了第 4 组的过拟合。边界说明：指南未记录实验运行日期；GaLore 损失曲线以截图（`images/ext_15.png`–`images/ext_29.png`）保存，不含原始 CSV 日志。

### 结果 2：DPO 与 PPO 偏好对齐对比及 72B 分布式 DPO

[docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) Part 6–8 解析了 PPO 的 4 模型并行计算结构（Policy、Reference、Reward、Value）与离线 DPO 的双模型结构（Policy + 冻结 Reference，经 `beta` 缩放），并引用 *Unpacking DPO and PPO*（TÜLU 2 13B、14 个偏好数据集）：PPO 在数学任务领先 DPO 最高 `2.5` 个百分点、通用任务领先 `1.2` 分（整体 `0.7` 分）；高质量偏好数据带来最高 `8%` 提升；70B 奖励模型在数学任务带来最高 `5%` 增益；定向提示将 Math 从 `46%` 提到 `62%`。

在 8 × H100（总显存 `640` GB）上对 70B 模型跑 DPO，仅 Policy（`140` GB）与 Reference（`140` GB）权重就占 `280` GB（`43.75%`），尚未计入优化器状态与激活。Part 8 给出 `Qwen/Qwen2.5-72B-Instruct` QLoRA DPO（`mlabonne/orpo-dpo-mix-40k`，`43,802` 条样本，`210,534,400` 可训练参数，`lora_r=4`、`lora_alpha=16`、`beta=0.1`、`max_steps=10`）在 DeepSpeed ZeRO-3（`loss: 0.6914`，`grad_norm: 3.3615094645372428`）与 Accelerate FSDP（`loss: 0.6931`，`2/10` 步速度 `3.37s/it`）下的配置与日志。边界说明：Part 8 日志为 10 步分布式跑通验证，不含完整 epoch 收敛曲线；Part 6 提及的 SimPO/CPO Notebook 未保存在本目录。

### 结果 3：SmolLM 全量 SFT 与单卡 H100 Unsloth 8B–14B 全量微调

[SmolLM-Full-Fine-Tuning](SmolLM-Full-Fine-Tuning/) 介绍 `SmolLM` `135M`、`360M` 与 `1.7B`（预训练去重语料 `252B` tokens：Cosmopedia v2 `28B`、FineWeb-Edu `220B`、Python-Edu `4B`；135M/360M 训练 `600B` tokens，1.7B 训练 `1T` tokens），并对 `HuggingFaceTB/SmolLM-135M` 执行全量 SFT（`HuggingFaceH4/ultrachat_200k`）和全量 DPO（`eval_steps=50`、`per_device_eval_batch_size=32`，日志训练损失 `0.693100`、验证损失 `0.693147`，奖励值约 `-5.77`，logits 约 `3.6`）。

[Unsloth-Full-SFT](Unsloth-Full-SFT/) 于 2025 年 4 月 19 日在单卡 `NC40ads_H100_v5`（NVIDIA H100 NVL `95830MiB` / `93.016` GB）上使用 Unsloth `2025.3.19`、`Transformers 4.51.3` 与 `Torch 2.6.0+cu124` 验证了梯度检查点、激活卸载与分页优化器下的 `bfloat16` 全量 SFT（`939,343` 条样本、`2` 轮、`14,676` 步，有效批大小 `2` × `64` = `128`）：

| 模型（2025-04-19，单卡 H100 NVL `95830MiB`） | 可训练参数量 | `nvidia-smi` 总显存占用 | 进程显存 | 日志步速 |
|---|---|---:|---:|---:|
| `meta-llama/Llama-3.1-8B` | 8B 全量（100%） | 55485MiB (58%) | 40108MiB | 24.44s/it (step 5/14676) |
| `microsoft/phi-4` | 14,659,507,200 (100.00%) | 91839MiB (96%) | 63778MiB | 58.87s/it (step 1/14676) |

该章硬件选型建议将 H100 `94` GB 对应 `14B`、H200 `141` GB 对应 `15B–25B`、AMD MI300X `192` GB 对应 `30B–50B`（上限 `40B–65B`）。边界说明：Unsloth 日志仅记录起步阶段（`1/14676` 与 `5/14676` 步）及对应 `nvidia-smi` 快照，未运行完整个 2 轮训练。

### 结果 4：Axolotl、LLaMA-Factory LoRA+ 与 DenseMixer MoE 微调

[Fine-Tuning-Tools-Axolotl-LLaMA-Factory](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/) 在 `NC40ads_H100_v5` 上对比了 Axolotl QLoRA（2024 年 6 月 30 日记录，`microsoft/Phi-3-mini-4k-instruct`，DeepSpeed ZeRO-3，`lora_r=16`，`checkpoint-63`）在开启 FlashAttention-2 后的 4 种推理部署方式，并记录了 LLaMA-Factory LoRA+（2025 年 5 月 15 日，`unsloth/llama-3-8b-Instruct-bnb-4bit`，`loraplus_lr_ratio=16.0`，可训练参数 `20,971,520` / `8,051,232,768` = `0.2605%`，`3.0` 轮，`222` 步）：

| 工具与场景（`NC40ads_H100_v5`） | 配置 | 耗时 | 吞吐 / 损失 | 观察结论 |
|---|---|---:|---:|---|
| Axolotl 场景 1 | 合并 BF16 + vLLM 推理 | 11.48 s | 219.90 tokens/s | 最快，回答详尽准确 |
| Axolotl 场景 2 | 合并 BF16 + HF Transformers 推理 | 45.78 s | 43.47 tokens/s | 准确且含更多上下文 |
| Axolotl 场景 3 | 合并后 BnB 4-bit + HF 推理 | 21.50 s | 24.93 tokens/s | 回答简洁 |
| Axolotl 场景 4 | 动态 BnB 基座 + 适配器 + HF 推理 | 95.35 s (加载 1.92 s) | 20.87 tokens/s | 最慢，存在重复文本 |
| LLaMA-Factory LoRA+（2025-05-15） | 4-bit Llama-3-8B，222 步，3 轮 | 246.2454 s | train_loss 0.7428（起自 1.266） | 7.2 samples/s，0.902 steps/s |

[DenseMixer-Better-MoE-Fine-Tuning](DenseMixer-Better-MoE-Fine-Tuning/) 针对硬 Top-K 稀疏 MoE 路由（如 `gpt-oss-20b` 中 `num_local_experts=32`、`num_experts_per_tok=4`，每次前向有 `28` 个未选中专家梯度恒为 0）的问题，在训练期增加未选中专家的 `no_grad` 敏感度前向与直通估计器（STE），使路由器收到全部 `32` 个专家的梯度信号，同时推理仍保持 Top-4 稀疏计算。在 `Standard_NC24ads_A100_v4` 上对 `Qwen3-30B-A3B-Base` 与 `Qwen1.5-MoE-A2.7B`（`HuggingFaceH4/ultrachat_200k`）做的多组 A/B QLoRA 验证均测得 DenseMixer 验证损失低于基线。边界说明：章节正文未打印具体 A/B 损失数值（上游论文基准表见 `DenseMixer-Better-MoE-Fine-Tuning/images/4.png`）。

### 结果 5：vLLM Multi-LoRA 服务实测与聊天模板路由

[EXAONE-Multi-LoRA-on-Azure](EXAONE-Multi-LoRA-on-Azure/) 在 `LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct`（`2.41B` 参数）上微调了 4 个领域 LoRA 适配器（`medical`、`legal`、`customer_support`、`code`；每领域 `80` 条 ShareGPT 样本见 [EXAONE-Multi-LoRA-on-Azure/data](EXAONE-Multi-LoRA-on-Azure/data/)，`rank=32`、`alpha=64`，覆盖 EXAONE 全部 7 个线性层，可训练参数 `43.99M` = `1.80%`，单适配器 `168` MB，训练 `30` 轮 / `90` 步），并在单卡 `NC40ads_H100_v5`（`95.8GB`，`vLLM 0.15.1`，`gpu_memory_utilization=0.9`，`max_model_len=4096`）上并发提供 5 个模型：

| 模型（`vLLM 0.15.1`，H100 NVL 95.8GB） | 训练损失（起 → 终） | 训练耗时 | 串行 TTFT | 串行吞吐 | 并发 TTFT | 并发吞吐 |
|---|---|---:|---:|---:|---:|---:|
| 基座（`EXAONE-3.5-2.4B-Instruct`） | — | — | 11.6ms | 346.3 tok/s | 19.8ms | 180.9 tok/s |
| `medical`（`r=32`，168 MB） | 2.233 → 0.027 | 143.6s | 12.9ms | 208.5 tok/s | 19.8ms | 180.8 tok/s |
| `legal`（`r=32`，168 MB） | 2.434 → 0.033 | 143.4s | 12.9ms | 210.6 tok/s | 19.7ms | 177.4 tok/s |
| `customer_support`（`r=32`，168 MB） | 2.759 → 0.029 | 142.3s | 12.9ms | 209.8 tok/s | 18.9ms | 180.5 tok/s |
| `code`（`r=32`，168 MB） | 1.862 → 0.025 | 144.8s | 12.9ms | 208.6 tok/s | 19.0ms | 170.0 tok/s |

压测峰值显存为 `87,685 MiB / 95,830 MiB`（`91.5%`；基座权重约 `~4.7 GiB` + 4 个适配器约 `~0.66 GiB`），各并发级别均 `0` 错误，`140` 次请求的前缀缓存命中率 `73.2%`（`3,680` / `5,030` prompt tokens，抢占 `0.0`）。[Multi-LoRA-adapter](Multi-LoRA-adapter/) 总结了 vLLM 通用多适配器模式（离线 `LoRARequest`、在线 `--lora-modules`，`max_lora_rank=32`、`max_model_len=2048`，覆盖 `Qwen/Qwen3-4B-Base` 与 `Meta-Llama-3-8B`）：常驻适配器按请求切换延迟 `≈0`，Jinja 聊天模板并非切换前置条件，仅在各适配器训练格式不同时用于对齐提示格式。边界说明：`EXAONE-3.5-2.4B-Instruct` 为非商用许可（NC），在 `transformers 4.57.6` 下服务需打 2 处补丁；`Multi-LoRA-adapter` 侧重工程模式与脚本，无实测吞吐表。

### 结果 6：Azure OpenAI 合成数据四步端到端 SFT

[4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) 在 Azure OpenAI Service（无需 GPU 虚拟机）跑通 4 步流程：从 `argilla/FinePersonas-v0.1`（2,100 万 / `21` million 条角色描述）抽取程序员人设，用 GPT-4o（`gpt-4o-2`）合成问答，生成 `aoai-final-sft.jsonl`，随后对 GPT-3.5 做 3 轮参数与数据迭代以平滑损失波动并缓解过拟合：

| AOAI SFT 轮次（GPT-3.5） | 训练样本数 | 轮次（Epochs） | 批大小（Batch size） | 学习率倍率 |
|---|---:|---:|---:|---:|
| 第 1 轮 SFT | 100 | 1 | 1 | 1 |
| 第 2 轮 SFT | 100 | 3 | 1 | 1 |
| 第 3 轮 SFT | 500 | 5 | 12 | 1 |

在嵌入式微控制器选型测试题上对照训练集评估，微调模型综合一致性约 `95%`（结构 `100%`、内容 `90%`、细节程度 `95%`、语言风格 `100%`）。另记录一次 GPT-4o SFT 参考耗时：`229,000` tokens、批大小 `12`，总计 `41` 分钟。边界说明：正文未记录运行日期；一致性分数为单题人工分项打分，非自动化多题评测集。

### 结果 7：领域 RAG 句向量模型对比微调

[Fine-Tuning-Sentence-Embeddings](Fine-Tuning-Sentence-Embeddings/) 使用 `MultipleNegativesRankingLoss`（`5` 轮、批大小 `8`）在 `shawhin/ai-job-embedding-finetuning` 上微调 `sentence-transformers/all-distilroberta-v1`，并在 `800` 篇文档的候选语料池（[Fine-Tuning-Sentence-Embeddings/corpus.jsonl](Fine-Tuning-Sentence-Embeddings/corpus.jsonl)）上用 FAISS `IndexFlatIP` 评测 `102` 条测试查询：

| 检索指标（`800` 篇文档池，`102` 条测试查询） | 基线（`all-distilroberta-v1`） | 微调后 | 变化 |
|---|---:|---:|---:|
| `Hit@1` | 0.275 | 0.598 | +32 pp |
| `Hit@3` | 0.392 | 0.775 | +38 pp |
| `Hit@10` | 0.529 | 0.892 | +36 pp |
| `MRR@10` | 0.351 | 0.694 | +0.34 |

边界说明：逐条查询对比表通过 Git LFS 存在 [Fine-Tuning-Sentence-Embeddings/rag_compare_report.csv](Fine-Tuning-Sentence-Embeddings/rag_compare_report.csv)；`1_train_embedding.py` 默认 `--base_model` 为 `intfloat/e5-base`，复现上表需显式传入 `--base_model sentence-transformers/all-distilroberta-v1`。

### 结果 8：CPU GGUF LoRA 动态加载与知识蒸馏

[GGUF-LoRA](GGUF-LoRA/) 对比了“PyTorch 合并后再转 GGUF”与“基座（`Llama-3.2-3B-Instruct`，`q4_0`）和 FP16 LoRA（`f16_LoRA.gguf`）分别转 GGUF 并在 `llama.cpp` 动态加载”两种路线：分开转换并动态加载的困惑度仅高出 `3%`，却免去了每次换适配器重新合并的开销；4-bit 量化使基座 CPU 推理速度从 `10.93` 提升至 `34.26` tokens/sec。使用 `llama-cli --threads 24 --ctx-size 1024 --batch-size 512 --ubatch-size 16` 加载 `ggml-model-q4_0.gguf` + `f16_LoRA.gguf` 的实测输出如下：

```text
llama_perf_context_print:        load time =     710.04 ms
llama_perf_context_print: prompt eval time =      86.86 ms /    14 tokens (    6.20 ms per token,   161.18 tokens per second)
llama_perf_context_print:        eval time =   25478.82 ms /   734 runs   (   34.71 ms per token,    28.81 tokens per second)
llama_perf_context_print:       total time =   25818.11 ms /   748 tokens
```

[Knowledge-Distillation](Knowledge-Distillation/) 用 4 行总表对比了量化、剪枝、蒸馏与微调，并运行了一个 `20` 轮 TensorFlow 教师-学生蒸馏脚本：损失从第 1 轮的 `1.1607104539871216` 降至第 20 轮的 `0.16305921971797943`，学生模型准确率 `0.78`。边界说明：`convert_lora_to_gguf.py` 不支持含 `embed_tokens` 或 `lm_head` 的 LoRA 适配器；蒸馏示例为小型合成数据分类演示，并非大模型蒸馏实验。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试，19 个 `unittest` 用例（第 1 步） | 你自己的电脑，只用 CPU | 1 秒以内 | 不产生 Azure 费用 |
| TinyLlama SFT，批大小 1、2、4、8 各训练 1 个 epoch（结果 1） | 未记录 | 3.1、2.2、1.7 和 1.3 小时 | 无价格：未记录硬件 |
| GaLore 全量微调 `Mistral-7B`，共 5 组实验（结果 1） | 1 × H100（`nvidia-smi` 截图显示为 NVIDIA H100 NVL） | 未记录；截图都停在训练中途，例如实验 1 用 48 分 14 秒跑到第 222 步（共 231 步） | 无价格：未记录 VM 规格 |
| 对 DPO 参考模型 `Mistral-7B` 做 SFT，在 `HuggingFaceH4/ultrachat_200k` 上跑 300 步（结果 2） | `nvidia-smi` 截图显示为 NVIDIA H100 NVL | 1 小时 13 分 56 秒 | 无价格：未记录 VM 规格 |
| `Mistral-7B` 的 DPO 训练，批大小 4、16 和 32（结果 2） | `nvidia-smi` 截图显示为 NVIDIA H100 NVL，主机 `h100vm` | 未记录 | 无价格：未记录 VM 规格 |
| `Qwen2.5-72B-Instruct` QLoRA DPO，DeepSpeed ZeRO-3 和 Accelerate FSDP 各跑 10 步（结果 2） | DeepSpeed 运行的 `nvidia-smi` 截图显示 2 × NVIDIA H100 NVL，主机 `h1002gpu` | 未记录；FSDP 日志停在第 2 步（共 10 步），用时 7 秒 | 无价格：未记录 VM 规格 |
| `SmolLM-135M` 全量 SFT 和 DPO，各 4,000 步（结果 3） | `nvidia-smi` 截图显示为 NVIDIA H100 NVL | 未记录；SFT 截图停在第 305 步（共 4,000 步），用时 9 分 28 秒 | 无价格：未记录 VM 规格 |
| Unsloth 数据准备：对 939,343 条样本做 map 和分词（结果 3） | 1 × H100 NVL 94 GB，Azure `NC40ads_H100_v5` | `Llama-3.1-8B`：1 分 2 秒；`phi-4`：3 分 51 秒（map 1 分 12 秒，分词 2 分 39 秒） | 0.12 美元和 0.45 美元 |
| Unsloth 全量 SFT，2 轮共 14,676 步（结果 3） | 1 × H100 NVL 94 GB，Azure `NC40ads_H100_v5` | 未记录：日志只到前几步，`Llama-3.1-8B` 5 步用了 2 分 7 秒（每步 24.44 秒），`phi-4` 1 步用了 58 秒（每步 58.87 秒） | 每小时 6.98 美元；完整训练没有计时 |
| Axolotl 对 `Phi-3-mini-4k-instruct` 做 QLoRA 微调，63 步（结果 4） | 1 × H100 NVL 94 GB，Azure `NC40ads_H100_v5` | 822.4583 秒（13 分 42 秒） | 1.59 美元 |
| Axolotl 微调后模型的 4 种推理场景测试（结果 4） | 1 × H100 NVL 94 GB，Azure `NC40ads_H100_v5` | 生成分别用了 11.48 秒、45.78 秒、21.50 秒和 95.35 秒；场景 4 另用 1.92 秒加载模型 | 计时的 176.03 秒共 0.34 美元 |
| LLaMA-Factory 对 4-bit `Llama-3-8B` 做 LoRA+ 微调，222 步（结果 4，第 4 步） | 1 × H100 NVL 94 GB，Azure `NC40ads_H100_v5` | 训练 246.2454 秒；整条命令的日志共 8 分 5 秒（07:22:21 到 07:30:26），其中下载 5.70 GB 模型用了 3 分 42 秒 | 训练 0.48 美元；整条命令 0.94 美元 |
| DenseMixer 与基线的 A/B QLoRA 对比（结果 4） | 1 × A100 80GB PCIe，Azure `Standard_NC24ads_A100_v4` | 未记录 | 每小时 3.673 美元 |
| EXAONE 训练数据：`generate_training_data.py` 调用 Azure OpenAI，每个领域生成 80 条（结果 5） | Azure OpenAI | 未记录 | Azure OpenAI 费用，未记录 |
| EXAONE LoRA 训练，4 个适配器各 90 步（结果 5，第 2 步） | 1 × H100 NVL 94 GB，Azure `NC40ads_H100_v5` | 每个适配器 142.3 秒到 144.8 秒，4 个共 574.1 秒 | 4 个共 1.11 美元 |
| EXAONE 在 vLLM 上的 Multi-LoRA 服务与压测，140 次请求（结果 5，第 2 步） | 1 × H100 NVL 94 GB，Azure `NC40ads_H100_v5` | 未记录；140 次请求的端到端延迟加起来是 83.1 秒 | 每小时 6.98 美元 |
| 在 Azure OpenAI 上用 GPT-4o 合成问答，再做 3 轮 GPT-3.5 SFT（结果 6） | Azure OpenAI Service，不用虚拟机 | 未记录 | Azure OpenAI 费用，未记录 |
| GPT-4o SFT 参考任务，229,000 个 token，批大小 12（结果 6） | Azure OpenAI Service，不用虚拟机 | 41 分钟；任务页面显示 41 分 28 秒 | Azure OpenAI 费用，未记录 |
| 句向量模型微调与检索评测（结果 7，第 3 步） | GPU 或 CPU，未记录具体硬件 | 未记录 | 无价格：未记录硬件 |
| 把基座模型和 LoRA 适配器转成 GGUF（结果 8） | 1 × A100 80GB PCIe，Azure `Standard_NC24ads_A100_v4` | 未记录 | 每小时 3.673 美元 |
| 2 次 `llama.cpp` 困惑度评测，564 个 chunk，24 线程，PPL 分别为 10.0486 和 10.3827（结果 8） | Azure `Standard_NC24ads_A100_v4` 的 CPU | 260,444.23 毫秒和 271,748.94 毫秒（4 分 20 秒和 4 分 32 秒） | 两次共 0.54 美元 |
| `llama-cli` CPU 推理测试：4-bit 基座加 FP16 LoRA，24 线程，748 个 token（结果 8） | Azure `Standard_NC24ads_A100_v4` 的 CPU | 总计 25,818.11 毫秒；加载 710.04 毫秒 | 0.03 美元 |
| 知识蒸馏示例，用 TensorFlow 训练 20 轮（结果 8） | 未记录 | 未记录 | 无价格：未记录硬件 |

数据来源：2026 年 12 月 8 日，在 Windows 上用 Python 3.13.17 把 `python -m unittest discover -s tests` 跑了 3 次，测得离线测试的耗时：每次都输出 `Ran 19 tests` 和 `OK`，unittest 报告用时 0.092 到 0.101 秒，算上解释器启动，每次 0.227 到 0.234 秒跑完。指南里的时间和 GPU 来自 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) 的截图和日志：Part 1 的 TinyLlama 对比表 [images/ext_05.png](images/ext_05.png)；Part 5 的 GaLore 进度条和 `nvidia-smi` 输出（[images/ext_18.png](images/ext_18.png) 显示 `222/231 48:14`）；Part 6 里 [images/ext_35.png](images/ext_35.png) 的 SFT 进度条 `[300/300 1:13:56, Epoch 0/1]`，以及 `nvidia-smi` 截图 [images/ext_36.png](images/ext_36.png) 和 [images/ext_41.png](images/ext_41.png)；Part 8 的截图 [images/1.png](images/1.png) 和日志行 `2/10 [00:07<00:26, 3.37s/it]`。SmolLM 的 GPU 和进度条在 [SmolLM-Full-Fine-Tuning/images/1.png](SmolLM-Full-Fine-Tuning/images/1.png) 和 [SmolLM-Full-Fine-Tuning/images/2.png](SmolLM-Full-Fine-Tuning/images/2.png) 里。Unsloth 的时间是 [Unsloth-Full-SFT/readme.md](Unsloth-Full-SFT/readme.md) 日志里的进度条读数。Axolotl 的训练时间是训练截图 [trainingsteps.png](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/images/trainingsteps.png) 里的 `train_runtime`；推理时间和 LLaMA-Factory 日志在 [Fine-Tuning-Tools-Axolotl-LLaMA-Factory/README.MD](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/README.MD) 里。EXAONE 的时间来自 [EXAONE-Multi-LoRA-on-Azure/README-CN.md](EXAONE-Multi-LoRA-on-Azure/README-CN.md) 的训练结果表和服务端指标。41 分钟来自 [4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/readme.md](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/readme.md) 的 Training time reference 一节，那里的任务截图 [images/1.png](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/images/1.png) 显示用时 41 分 28 秒。困惑度评测的时间是 [GGUF-LoRA/images/1.png](GGUF-LoRA/images/1.png) 和 [GGUF-LoRA/images/2.png](GGUF-LoRA/images/2.png) 里的 `llama.cpp` 输出，章节正文没有嵌入这两张截图；`llama-cli` 的时间是它在 [GGUF-LoRA/readme.md](GGUF-LoRA/readme.md) 里打印的计时。VM 规格来自有“在 Azure 上运行”一节的章节里的表格；指南和 SmolLM 章节只显示了 GPU，没有 VM 规格，句向量和知识蒸馏两个章节既没有记录硬件，也没有记录运行时间。价格是 Azure Retail Prices API 的 Linux 按需目录价，2026 年 12 月 8 日读取：在 East US，`Standard_NC40ads_H100_v5`（即 `NC40ads_H100_v5` 的全称）每小时 6.98 美元，`Standard_NC24ads_A100_v4` 每小时 3.673 美元。各章节都没有记录虚拟机所在的区域，所以表里按 East US 计算；EXAONE 章节的部署清单把虚拟机建在 `koreacentral`，那里 `Standard_NC40ads_H100_v5` 每小时 9.423 美元。每行的费用只算该行实测的时间：虚拟机准备、模型下载和加载（LLaMA-Factory 整条命令那一项除外）、两次运行之间的时间、空闲时间、存储、网络和 Azure OpenAI 费用都没有算在内。

## 操作步骤

按下面步骤检出本专题、运行离线测试，并按需执行各章节内的训练与评测脚本。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本地机器 | 稀疏检出本专题、拉取 Git LFS 文件、运行离线测试 | `git clone --filter=blob:none --sparse ...`、`python -m unittest discover -s tests -v` | 1 分钟以内 |
| 2 | GPU 虚拟机（`NC40ads_H100_v5`） | 训练 4 个 EXAONE 领域 LoRA 并用 vLLM Multi-LoRA 启动服务 | `bash scripts/train_all.sh`、`vllm serve ... --enable-lora --max-lora-rank 32` | 每个适配器约 143 秒（训练）；服务启动耗时未记录 |
| 3 | GPU 虚拟机或 CPU | 构建语料池、微调句向量模型、评测 RAG 检索指标 | `python 1_train_embedding.py --base_model sentence-transformers/all-distilroberta-v1 --epochs 5 --bsz 8`、`python 0_build_corpus.py --size 800`、`python 2_eval_retrieval.py` | 未记录 |
| 4 | GPU 虚拟机 / CPU / Azure OpenAI | 运行其余章节流程（LLaMA-Factory、Axolotl、Unsloth、DenseMixer、GGUF-LoRA、AOAI SFT） | 见下方命令及各章节 README | LLaMA-Factory 约 246 秒；AOAI GPT-4o 41 分钟；其余未记录 |

前置条件：

- **离线测试（第 1 步）。** Python 3.10+（仅用标准库，无需 GPU、Azure 订阅或联网）；如需查看图片或 `rag_compare_report.csv`，需安装 Git LFS。
- **EXAONE Multi-LoRA（第 2 步）。** Azure `NC40ads_H100_v5`（1 × H100 NVL 94GB）或 A100 80GB 虚拟机、Python 3.11、CUDA 12.x、`peft>=0.15.0`、`datasets`、`accelerate`；训练用 `transformers==5.1.0`，服务用 `vllm==0.15.1`（`transformers==4.57.6`、`torch==2.9.1`）加 2 处 EXAONE 兼容补丁。
- **句向量 RAG 微调（第 3 步）。** Python 3.11 并安装 `Fine-Tuning-Sentence-Embeddings/requirements.txt`（`torch>=2.1`、`sentence-transformers>=2.6`、`datasets`、`faiss-gpu`、`openai`、`python-dotenv`、`tqdm`）。
- **其他章节（第 4 步）。** Axolotl、LLaMA-Factory、Unsloth 需 `NC40ads_H100_v5`；DenseMixer 与 GGUF 转换需 `Standard_NC24ads_A100_v4`；[4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) 需 Azure OpenAI Service 访问权限。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/LLM-Fine-Tuning-and-Alignment
git lfs pull --include "Deep-Learning/LLM-Fine-Tuning-and-Alignment/**"
cd Deep-Learning/LLM-Fine-Tuning-and-Alignment
python -m unittest discover -s tests -v
```

预期输出：

```text
Ran 19 tests in <n>s

OK
```

### 2. 训练并在 vLLM 上部署 EXAONE Multi-LoRA 适配器

进入 `EXAONE-Multi-LoRA-on-Azure/` 后执行：

```bash
pip install -r requirements.txt
pip install transformers==5.1.0
bash scripts/train_all.sh /data/EXAONE-3.5-2.4B-Instruct
pip install transformers==4.57.6
vllm serve /data/EXAONE-3.5-2.4B-Instruct \
  --trust-remote-code \
  --port 8080 \
  --gpu-memory-utilization 0.5 \
  --enable-lora \
  --max-lora-rank 32 \
  --max-model-len 4096 \
  --lora-modules \
    medical=/data/exaone-lora-medical \
    legal=/data/exaone-lora-legal \
    customer_support=/data/exaone-lora-customer_support \
    code=/data/exaone-lora-code
python scripts/test_multi_lora.py
python scripts/benchmark_multi_lora.py
```

预期结果：4 个适配器各训练 90 步（H100 NVL 上约 142–145 秒），最终损失 0.025–0.033；`/v1/models` 返回 5 个模型（基座 + 4 个适配器）；`benchmark_multi_lora.py` 输出串行与并发吞吐表且 0 错误。

### 3. 微调句向量模型并评测 RAG 检索

进入 `Fine-Tuning-Sentence-Embeddings/` 后执行：

```bash
pip install -r requirements.txt
python 1_train_embedding.py --base_model sentence-transformers/all-distilroberta-v1 --epochs 5 --bsz 8
python 0_build_corpus.py --size 800
python 2_eval_retrieval.py
python 3-rag_batch_eval.py
```

`2_eval_retrieval.py` / `3-rag_batch_eval.py` 在 800 篇语料池、102 条测试查询上的预期输出：

```text
Overall Metrics
  Hit@1  : 0.275  →  0.598
  Hit@3  : 0.392  →  0.775
  Hit@10 : 0.529  →  0.892
  MRR@10 : 0.351  →  0.694
```

### 4. 运行其余章节流程

按对应章节 README 中的命令执行：

- **LLaMA-Factory LoRA+**（[Fine-Tuning-Tools-Axolotl-LLaMA-Factory](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/)）：`llamafactory-cli train train_llama3.json`（4-bit Llama-3-8B 预期 222/222 步、约 246 秒、`train_loss = 0.7428`）与 `llamafactory-cli chat chat_llama3.json`。
- **Axolotl QLoRA**（[Fine-Tuning-Tools-Axolotl-LLaMA-Factory](Fine-Tuning-Tools-Axolotl-LLaMA-Factory/)）：`accelerate launch -m axolotl.cli.train 1.yaml`。
- **72B 分布式 DPO**（[docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) Part 8）：`deepspeed fsdp+QLoRA_deepspeed.py` 或 `accelerate launch --config_file config_fsdp.yaml fsdp+QLoRA.py`。
- **CPU GGUF LoRA**（[GGUF-LoRA](GGUF-LoRA/)）：`python llama.cpp/convert_hf_to_gguf.py ./SFT_LoRA_Merged/ --outtype f16 --outfile ./SFT_LoRA_Merged/FP16.gguf`、`python llama.cpp/convert_lora_to_gguf.py --outfile ./SFT_LoRA_Merged/f16_LoRA.gguf --outtype f16 ./Llama-3.2-3B-Instruct-UltraChat/`，随后运行 `llama-cli -m ../Llama-3.2-3B-Instruct/ggml-model-q4_0.gguf --lora ../SFT_LoRA_Merged/f16_LoRA.gguf --threads 24 --ctx-size 1024 --batch-size 512 --ubatch-size 16`。
- **DenseMixer / SmolLM / Unsloth / AOAI SFT / 知识蒸馏**：按 [DenseMixer-Better-MoE-Fine-Tuning](DenseMixer-Better-MoE-Fine-Tuning/)、[SmolLM-Full-Fine-Tuning](SmolLM-Full-Fine-Tuning/)、[Unsloth-Full-SFT](Unsloth-Full-SFT/)、[4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice](4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) 和 [Knowledge-Distillation](Knowledge-Distillation/) 中的脚本和步骤运行。

### 某一步停下来时

| 看到的问题 | 怎么处理 |
|---|---|
| `ValueError: Unable to create tensor, you should probably activate truncation and/or padding` | 在分词器调用中开启 `padding=True` 与 `truncation=True` 并显式设置 `max_length`（见 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) Part 1） |
| 用 `vllm==0.15.1` 启动 EXAONE 报 `ImportError: cannot import name 'RopeParameters'` | 按 [EXAONE-Multi-LoRA-on-Azure](EXAONE-Multi-LoRA-on-Azure/) 为 `configuration_exaone.py` 和 `modeling_exaone.py` 应用 2 处兼容补丁 |
| 用 PEFT + `transformers 5.x` 训练 EXAONE 报 `NotImplementedError: get_input_embeddings` | 添加 `model.get_input_embeddings = lambda: model.transformer.wte` 补丁（`scripts/train_lora_sft.py` 与 `scripts/create_lora_adapters.py` 已内置） |
| 端口 `8000` 报 `OSError: Address already in use` | Azure GPU 虚拟机常由 JupyterHub 占用 `8000` 端口；启动 `vllm serve` 时改为 `--port 8080` |
| Multi-LoRA 服务或全量 SFT 出现 CUDA OOM | 降低 `--gpu-memory-utilization`（从 `0.5`–`0.7` 起步）、按最大适配器秩设置 `--max-lora-rank`、启用 `paged_adamw_8bit`，或减小批大小并提高 `gradient_accumulation_steps` |
| `0_build_corpus.py` 抛出 `ValueError: 可用独特负样本只有 <N> 条，不足以凑到 <size> 条` | 传入小于去重负样本池规模的 `--size`（例如 `--size 800`） |
| `convert_lora_to_gguf.py` 拒绝转换某个 LoRA 适配器 | 检查适配器是否包含 `embed_tokens` 或 `lm_head`；`llama.cpp` 暂不支持单独转换这两个模块，需先在 PyTorch 中合并基座再运行 `convert_hf_to_gguf.py` |
| vLLM 路由到错误适配器或输出质量下降 | 核对请求 `model` 字段与 `--lora-modules` 注册名一致，并传入匹配适配器训练格式的 Jinja 聊天模板（见 [Multi-LoRA-adapter](Multi-LoRA-adapter/)） |
| `rag_compare_report.csv` 或图片文件只有约 130 字节的 `version https://git-lfs.github.com/spec/v1` | 执行 `git lfs pull --include "Deep-Learning/LLM-Fine-Tuning-and-Alignment/**"` 拉取真实文件 |
