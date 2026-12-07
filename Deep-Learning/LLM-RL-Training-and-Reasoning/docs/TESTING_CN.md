# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明仓库里每项检查的运行命令、各离线测试类断言的内容，以及离线测试覆盖不到的范围。

## 检查清单

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线单元测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 目录结构和并入章节完整；全部 `.py` 文件与 notebook 代码单元可通过 `ast` 解析；从 `scripts/embedded_grpo_train.py` 与 `scripts/embedded_infer.py` 提取的纯函数能按说明拼接模板、提取 C 代码并计算格式奖励；Part 4 GRPO 与 BF16/FP16 数值算例可复算；notebook 保存输出和 README 实现效果数字与源文件一致 | GPU 训练收敛、编译器实跑或 Hugging Face 下载 |
| 嵌入式 GRPO 快速冒烟运行 | `cd scripts && ./run_train.sh test` | Linux、单卡 NVIDIA H100 或 A100（建议 80 GB）、CUDA、`clang`、`cppcheck`、`arm-none-eabi-gcc`、`requirements.txt` 中的依赖、Hugging Face 访问 | `Qwen/Qwen2.5-Coder-7B` 可通过 Unsloth 加载并完成 10 步格式加语法奖励的 GRPO 训练 | 在外部 STM32 代码库上的泛化准确率 |
| 嵌入式推理语法检查 | `python scripts/embedded_infer.py --model_dir outputs_embedded/embedded_coder_final --task "Initialize GPIO PA5 as output for LED"` | 上一步产出的合并权重与 `clang` | 合并模型能生成 C 代码并配合 `STM32_STUB_HEADERS` 通过 `clang -fsyntax-only` 检查 | 硬件上电执行或完整 `arm-none-eabi-gcc` 链接 |
| Budget Forcing Notebook | 运行 [`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](../Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb) 中的单元 | Linux、单卡 NVIDIA A100 40 GB 或更大显存、`flash_attn`、`vllm`、`trl`、Hugging Face 访问 | 在 `simplescaling/s1K_tokenized` 上完成 LoRA SFT，并用 vLLM 以 `"Wait"` 拦截停止符延长推理 | 模型本身存在错误判断时能提高正确率 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

全部 19 项测试不调用 GPU、编译器、网络或云服务，仅使用 Python 标准库。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `RepositoryStructureTests` | 3 | 根目录中英文 README、`requirements.txt` 与四个 `docs/` 页面均存在且非空；两个并入章节目录（`BF16-FP16-RL/` 与 `Budget-Forcing-Inference/`）原始文件完整；`scripts/` 下三个脚本及 `README.md` 引用的全部本地 `<img>` 文件均存在 |
| `ScriptSyntaxAndAstTests` | 4 | 项目下全部 `.py` 文件通过 `ast.parse` 语法检查；`scripts/embedded_grpo_train.py` 包含全部 15 个预期函数、8 条 `EMBEDDED_TASKS` 以及 `STM32_STUB_HEADERS` 中的 `GPIO_PIN_RESET` / `GPIO_PIN_SET`；`scripts/embedded_infer.py` 定义 `chat_template`、`extract_code`、`main` 与 `--model_dir` / `--task` 参数；`scripts/run_train.sh` 包含全部 5 个模式分支（`test`、`sft`、`grpo`、`full`、`full_compile`），且两份 `requirements.txt` 包含所需依赖 |
| `PureFunctionBehaviorTests` | 4 | `extract_code` 能从 `<code>` 标签、围栏 C 代码块和纯 C 文本中提取代码；`reward_format` 对完整输出、短仅思考输出、长仅思考回退输出（`len > 20`）和空输出分别返回 `[4.0, 1.0, 2.0, 0.0]`；`build_messages` 与 `embedded_infer.chat_template` 按约定生成角色标记；Part 4 的 GRPO 相对优势算例（`0.625`、`0.148`、`[-0.169, 1.182, -1.519, 0.507]`）与 `BF16-FP16-RL` 的 logit 舍入算例（`[10.231, 10.237, 10.225]`，涵盖 128 档合并 `10.231`/`10.237` 与真实 IEEE 754 BF16 全部坍塌到 `10.25`）数值复算一致 |
| `NotebookArtifactTests` | 3 | `Budget-Forcing-Inference` notebook 为合法 JSON、含 7 个单元且去除 `!` 魔法行后所有 Python 单元通过 `ast.parse`；Cell 5 保存输出包含 `NVIDIA A100-SXM4-40GB`、`1,000` 样本、`155` 步、`40,370,176` 可训练参数、`170.49 minutes`、`37.047 GB`（`93.655 %`）峰值显存以及 `0.458100` / `0.484100` 损失；Cell 7 保存输出包含 `v0.7.2`、`Qwen/Qwen2.5-7B-Instruct`、`14.2487 GB` 权重、`16.91GiB` KV 缓存、`41.35 seconds` 初始化、`"How many r in raspberry?"` 以及至少两次 `"Wait,"` 续写 |
| `EvidenceParityTests` | 5 | 结果 1 到 4 引用的核心数字逐字存在于 `docs/EXPLANATION.md` 与 `BF16-FP16-RL/README.md`；`README.md` 与 `README-CN.md` 均包含 5 个编号问题与 5 个编号结果；`README.md` 实现效果列表中的每一个多位数或小数数字均可在项目源文件中找到 |

## 离线测试未覆盖的范围

- **GPU 实机训练与推理。** `scripts/embedded_grpo_train.py`、`scripts/embedded_infer.py`、`docs/EXPLANATION_CN.md` 中内嵌的 `Qwen3-4B` / `Phi-4` / `Gemma 3 270M` 代码，以及 `Budget-Forcing-Inference` notebook 均需要 CUDA GPU（`40–80 GB` 显存）和 Hugging Face 权重。
- **编译器调用。** `check_syntax`、`check_compile` 和 `run_cppcheck` 依赖 Linux 外部工具链（`clang`、`arm-none-eabi-gcc`、`cppcheck`），`unittest` 不执行这些二进制程序。
- **保持原样的脚本与 notebook 差异。** `scripts/run_train.sh` 在 `full_compile` 模式传入 `--no-use_syntax_only`，而 `scripts/embedded_grpo_train.py` 以 `action="store_true"` 定义 `--use_syntax_only`；`Budget-Forcing-Inference` notebook 的 Cell 7 源码改为 `microsoft/phi-4`，但保存输出来自 `Qwen/Qwen2.5-7B-Instruct`。两处原始文件均保持未改，并在 [`README-CN.md`](../README-CN.md) 中如实说明。
