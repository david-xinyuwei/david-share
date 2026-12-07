# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页列出仓库里的各项检查、运行命令、每个离线测试类断言的内容，以及哪些内容不在离线测试范围内。

## 四类检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线单元测试 | `python -m unittest discover -s tests -v` | 仅 Python 3 标准库 | 根目录双语 README、`EXPERIMENT-REPORT.md`、`docs/` 页面、根目录脚本和 `Agent-Lighting/` 章节文件完好；全部 32 个 `.py` 文件通过 `ast` 语法解析；从根目录和章节脚本提取的纯奖励函数与 AST 校验函数按预期工作；`data/*.jsonl` 格式/行数与 `logs/*.log` 标记一致（兼容 Git LFS 指针）；README 实现效果里的数字与日志和报告一致 | GPU 训练收敛、Azure OpenAI 调用或 Hugging Face 下载 |
| 数据下载与转换 | `python download_and_prepare_data.py` | 装有 `datasets` 的 Python 与 Hugging Face 访问（不需要 Azure OpenAI Key） | `bitext`（26,872 行中抽样 400 行）和 `Console-AI/IT-helpdesk-synthetic-tickets`（500 行）可转换为 `850` 条 SFT 训练集、`50` 条验证集及 `100` 对 DPO 数据（`33` / `33` / `34`） | 模型训练或评测分数 |
| SFT + 混合奖励 GRPO + DPO 流程 | `python train_sft_aipc.py ...`，再运行 `python l5_hybrid_pipeline.py` | Linux、1 张 NVIDIA A100 80 GB（`Standard_NC24ads_A100_v4`）、`requirements.txt` 中的依赖、`meta-llama/Llama-3.2-3B-Instruct` 权重及 Azure OpenAI `gpt-5.2` 凭据 | 端到端跑通 SFT（V1.1）、混合奖励 GRPO（V1.1+）、增量 DPO（V1.2/V1.3/V1.4）与 8 题 GPT-5.2 评测 | 8 题评测集之外的泛化表现 |
| Agent Lightning 数学推理 GRPO 流程 | `cd Agent-Lighting && python train_math_agent_vllm.py` | Linux、1 张 NVIDIA A100 80 GB、`agentL_h100.yml`（`verl==0.5.0`、`vllm==0.7.0`、`ray==2.10.0`、`agentlightning`）、`Qwen/Qwen2.5-3B-Instruct` 及用于数据生成与判分的 Azure OpenAI 凭据 | `@agl.rollout` + `agl.VERL` GRPO 使用 `<think>`/`<answer>` 奖励函数训练 `Qwen2.5-3B-Instruct` | 不跑评估脚本时的最终准确率 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

20 项测试仅使用 Python 标准库，不调用 GPU、云服务或外网。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `RepositoryStructureTests` | 3 | 根目录 `README.md`、`README-CN.md`、`EXPERIMENT-REPORT.md`、`requirements.txt` 和 4 个 `docs/` 页面存在且非空（`docs/*_CN.md` 同时回链 `../README-CN.md` 与 `../README.md`）；`Agent-Lighting/` 和 `Agent-Lighting/aipc_flywheel/` 保留全部预期文件；17 个根目录 `.py` 脚本全部存在 |
| `ScriptSyntaxAndAstTests` | 4 | 根目录、`Agent-Lighting/`、`Agent-Lighting/aipc_flywheel/` 和 `tests/` 下全部 32 个 `.py` 文件通过 `ast.parse`；`l5_hybrid_pipeline.py`、`train_grpo_aipc.py`、`generate_feedback_v1.4.py`、`Agent-Lighting/train_math_agent_vllm.py` 与 `Agent-Lighting/aipc_flywheel/reward_functions.py` 定义了预期函数；两份 `requirements.txt` 包含预期核心依赖 |
| `PureFunctionBehaviorTests` | 5 | `l5_hybrid_pipeline.py` 的 `rule_reward` 对结构化 VPN 回复评分落在 `[0.4, 0.5]`、对 `"I don't know."` 评 `0.0`；`train_grpo_aipc.py` 的 `reward_function` 给结构化 AIPC 回答高于含数据中心幻觉词回答的分数且落在 `[0.0, 1.0]`；`generate_feedback_v1.4.py` 的 `has_valid_python` 能区分合法 Python 代码块、语法错误代码块与纯文本；`Agent-Lighting/train_math_agent_vllm.py` 的 `compute_reward` 给带 `<think>` 与正确 `<answer>27</answer>` 高于 `3.0` 的奖励并对错答扣分；`Agent-Lighting/aipc_flywheel/reward_functions.py` 的 `compute_aipc_reward` 给结构化 AIPC 回答高于短答与幻觉回答的分数且落在 `[0.0, 1.0]` |
| `DataAndLogFormatTests` | 4 | SFT JSONL（`850` / `50` / `850` 行）和 DPO JSONL（`33` / `33` / `34` 对及样本副本）为合法 JSON 且含必要字段（若检出为 Git LFS 指针则校验指针格式）；全部 14 个 `logs/*.log` 存在且关键日志含完成标记；`logs/l5_hybrid.log` 包含 20 条 GRPO 奖励记录（第 5 步 `0.2299` 到第 100 步 `0.2658`，均值 `0.2191`，18/20 条 `frac_reward_zero_std = 0.0`）以及最终 `4.5/10` 对 `5.0/10`（`+11.1%`） |
| `EvidenceParityTests` | 4 | `EXPERIMENT-REPORT.md`、`logs/sft_train_v2.log`、`logs/l5_pipeline.log`、`Agent-Lighting/README.md` 与 `Agent-Lighting/aipc_flywheel/EXPERIMENT-REPORT.md` 中的关键数字逐字存在于源文件；`README.md` 与 `README-CN.md` 均包含 5 个编号问题和 5 个编号结果；`README.md` 实现效果列表中的每个多位数或小数均可在项目源文件中找到 |

## 离线测试不覆盖的范围

- **真实 GPU 训练与推理。** 训练 `meta-llama/Llama-3.2-3B-Instruct`、`Qwen/Qwen2.5-3B-Instruct` 或 `Phi-3.5-mini-instruct` 需要 80 GB CUDA GPU（`Standard_NC24ads_A100_v4`）与模型权重。
- **Azure OpenAI 判分与数据生成。** `l5_hybrid_pipeline.py` 中的 `gpt_judge`、`grpo_gpt_judge_pipeline.py` 中的 `gpt52_judge_reward`、`generate_aipc_new_data.py` 与 `Agent-Lighting/judge_with_llm_agl.py` 需调用 Azure OpenAI，不在离线测试中运行。
- **保留文件中的既有差异（未修改原件）。** `logs/l5_hybrid.log` 记录 8 题评估 Base `4.5/10` 对 V1.4 `5.0/10`（`+11.1%`），而 `EXPERIMENT-REPORT.md` 记为 Base `4.0/10` 对 V1.4 `5.0/10`（`+25%`）；`EXPERIMENT-REPORT.md` 日志表把 SFT `2.22 → 0.05` 指向了 `logs/sft_train.log` 而非实际所在的 `logs/sft_train_v2.log`；`l5_hybrid_pipeline.py` 与 `grpo_gpt_judge_pipeline.py` 在评估循环硬编码了 `/root/Llama-3.2-3B-Instruct`；`Agent-Lighting/run_full_evaluation_v5.sh` 引用了仓库中不存在的 `inference_validation.py`。上述原有日志、报告、脚本与 `Agent-Lighting/` 文件均保持原样，并在 [中文 README](../README-CN.md) 中明确注明。
