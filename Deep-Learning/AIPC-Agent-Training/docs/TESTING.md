# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page lists each check in the repository, the command to run it, what each offline test class asserts, and what is not tested offline.

## Checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline unit tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | root README pair, `EXPERIMENT-REPORT.md`, `docs/` pages, root `.py` scripts, and `Agent-Lighting/` chapter files are intact; all 32 `.py` files parse cleanly with `ast`; pure reward and AST-validation functions extracted from root and chapter scripts behave as specified; `data/*.jsonl` schemas/counts and `logs/*.log` markers match (with Git LFS pointer fallback); README Results numbers match the project's logs and reports | live GPU training convergence, Azure OpenAI calls, or Hugging Face downloads |
| Dataset download and conversion | `python download_and_prepare_data.py` | Python with `datasets`, Hugging Face access (no Azure OpenAI key) | `bitext` (26,872 rows, 400 sampled) and `Console-AI/IT-helpdesk-synthetic-tickets` (500 rows) convert into `850` SFT train / `50` val rows and `100` DPO pairs (`33` / `33` / `34`) | model training or evaluation scores |
| SFT + hybrid GRPO + DPO pipeline | `python train_sft_aipc.py ...`, then `python l5_hybrid_pipeline.py` | Linux, 1 NVIDIA A100 80 GB (`Standard_NC24ads_A100_v4`), packages in `requirements.txt`, `meta-llama/Llama-3.2-3B-Instruct` weights, and Azure OpenAI `gpt-5.2` credentials | full SFT (V1.1), hybrid-reward GRPO (V1.1+), incremental DPO chain (V1.2/V1.3/V1.4), and 8-question GPT-5.2 comparison execute end to end | generalization beyond the 8-question evaluation set |
| Agent Lightning math GRPO pipeline | `cd Agent-Lighting && python train_math_agent_vllm.py` | Linux, 1 NVIDIA A100 80 GB, `agentL_h100.yml` (`verl==0.5.0`, `vllm==0.7.0`, `ray==2.10.0`, `agentlightning`), `Qwen/Qwen2.5-3B-Instruct`, and Azure OpenAI credentials for data generation/judging | `@agl.rollout` + `agl.VERL` GRPO trains `Qwen2.5-3B-Instruct` with `<think>`/`<answer>` rewards | accuracy without running the evaluation scripts |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 20 tests use only the Python standard library. They call no GPU, cloud endpoint, or external network.

| Test class | Tests | What it asserts |
|---|---|---|
| `RepositoryStructureTests` | 3 | root `README.md`, `README-CN.md`, `EXPERIMENT-REPORT.md`, `requirements.txt`, and all four `docs/` pages exist and are non-empty (`docs/*_CN.md` link back to both `../README-CN.md` and `../README.md`); `Agent-Lighting/` and `Agent-Lighting/aipc_flywheel/` retain all expected files; all 17 root `.py` scripts exist |
| `ScriptSyntaxAndAstTests` | 4 | all 32 `.py` files across the root, `Agent-Lighting/`, `Agent-Lighting/aipc_flywheel/`, and `tests/` parse with `ast.parse`; `l5_hybrid_pipeline.py`, `train_grpo_aipc.py`, `generate_feedback_v1.4.py`, `Agent-Lighting/train_math_agent_vllm.py`, and `Agent-Lighting/aipc_flywheel/reward_functions.py` define their expected functions; both `requirements.txt` files list the expected core packages |
| `PureFunctionBehaviorTests` | 5 | `rule_reward` from `l5_hybrid_pipeline.py` scores a structured VPN response in `[0.4, 0.5]` and `"I don't know."` as `0.0`; `reward_function` from `train_grpo_aipc.py` ranks a structured AIPC response above a datacenter-hallucinated response within `[0.0, 1.0]`; `has_valid_python` from `generate_feedback_v1.4.py` separates valid Python blocks from syntax errors and plain text; `compute_reward` from `Agent-Lighting/train_math_agent_vllm.py` rewards `<think>` + correct `<answer>27</answer>` above `3.0` and penalizes wrong answers; `compute_aipc_reward` from `Agent-Lighting/aipc_flywheel/reward_functions.py` scores structured AIPC replies above short and hallucinated replies within `[0.0, 1.0]` |
| `DataAndLogFormatTests` | 4 | SFT JSONL files (`850` / `50` / `850` rows) and DPO JSONL files (`33` / `33` / `34` pairs and sample mirrors) have valid JSON and required fields (or valid Git LFS pointers if checked out as pointers); all 14 `logs/*.log` files exist and key run logs carry their completion markers; `logs/l5_hybrid.log` contains 20 GRPO reward logs (step 5 `0.2299` to step 100 `0.2658`, mean `0.2191`, 18/20 with `frac_reward_zero_std = 0.0`) and final `4.5/10` vs `5.0/10` (`+11.1%`) |
| `EvidenceParityTests` | 4 | key numbers in `EXPERIMENT-REPORT.md`, `logs/sft_train_v2.log`, `logs/l5_pipeline.log`, `Agent-Lighting/README.md`, and `Agent-Lighting/aipc_flywheel/EXPERIMENT-REPORT.md` exist verbatim in their source files; both `README.md` and `README-CN.md` have 5 numbered questions and 5 numbered results; every multi-digit or decimal number in the `README.md` Results list appears in the project's source files |

## What is not tested offline

- **Live GPU training and inference.** Training `meta-llama/Llama-3.2-3B-Instruct`, `Qwen/Qwen2.5-3B-Instruct`, or `Phi-3.5-mini-instruct` requires an 80 GB CUDA GPU (`Standard_NC24ads_A100_v4`) and model weights.
- **Azure OpenAI judge and data generation.** `gpt_judge` in `l5_hybrid_pipeline.py`, `gpt52_judge_reward` in `grpo_gpt_judge_pipeline.py`, `generate_aipc_new_data.py`, and `Agent-Lighting/judge_with_llm_agl.py` call Azure OpenAI and are not invoked offline.
- **Unmodified legacy discrepancies in preserved files.** `logs/l5_hybrid.log` records 8-question Base `4.5/10` vs V1.4 `5.0/10` (`+11.1%`) while `EXPERIMENT-REPORT.md` records Base `4.0/10` vs V1.4 `5.0/10` (`+25%`); `EXPERIMENT-REPORT.md` points SFT `2.22 → 0.05` to `logs/sft_train.log` instead of `logs/sft_train_v2.log`; `l5_hybrid_pipeline.py` and `grpo_gpt_judge_pipeline.py` hardcode `/root/Llama-3.2-3B-Instruct` in evaluation; `Agent-Lighting/run_full_evaluation_v5.sh` references an uncommitted `inference_validation.py`. All existing logs, reports, scripts, and `Agent-Lighting/` files are preserved unchanged and noted in [`README.md`](../README.md).
