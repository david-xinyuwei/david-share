# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../readme.md)

本页说明本目录中的离线检查项验证什么、怎么运行、每个测试类断言什么，以及哪些部分未做离线测试。

## 检查项

| 检查项 | 命令 | 依赖 | 能证明什么 | 不能证明什么 |
|---|---|---|---|---|
| 离线单元测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3.10+ 标准库 | `Phi-3.5-MoE-instruct` 总参数与单 token 活跃参数的精确算术；BF16 与 4-bit 分组量化的静态权重显存估算；Phi-4 vLLM 日志显存与吞吐及 Phi-3 QLoRA 损失表与 `docs/EXPLANATION.md` 原文的一致性；`examples/phi_model_specs.py` 命令行运行；根目录 `readme.md` / `README-CN.md` 文件名与核心数字溯源 | 在线 GPU 量化、vLLM 实际推理或 Hugging Face 权重的训练收敛 |
| 核算示例命令行 | `python examples/phi_model_specs.py` | 仅需 Python 3.10+ 标准库 | 参数量、权重显存、vLLM 日志与微调汇总能以退出码 0 正常打印（支持 `--json` 输出结构化结果） | 已记录实验之外的第三方框架运行时显存开销 |

## 离线测试

```bash
python -m unittest discover -s tests -v
```

全部 16 项测试仅使用 Python 标准库，不发起网络请求，不需要 GPU 或 Azure 登录。

| 测试类 | 测试数 | 断言内容 |
|---|---|---|
| `TestPhi35MoEArchitecture` | 3 | `compute_moe_parameter_counts()` 根据 `Phi-3.5-MoE-instruct` 的 `config.json` 字段精确算出 `41,873,153,344` 总参数（`41.9B`）与 `6,640,999,744` 活跃参数（`6.6B`）；这些字段均存在于 `docs/EXPLANATION.md`；非法注意力头数或专家数会抛出 `ValueError` |
| `TestQuantizationMemory` | 4 | `estimate_weight_memory()` 计算 Phi-4（`14B`）、Phi-3.5-MoE（`41.87B`）和 Phi-3.5-mini（`3.82B`）的 BF16 与 4-bit 分组量化权重显存（对称 Auto-Round `4.125` bits/param，非对称 AWQ `4.15625` bits/param）；验证 Phi-3.5-MoE BF16 超过 `80 GB` 而 4-bit 可放进单卡；非法参数量、位宽或分组大小会抛出 `ValueError` |
| `TestPhi4VllmLogParity` | 3 | `verify_phi4_vllm_log()` 复现日志中的 `11.89 GiB` 显存预算（`79.25 × 0.15 = 8.51 + 0.26 + 0.94 + 2.18`）、`104` 输入 + `1048` 输出 = `1152` tokens、`1.58` requests/sec 与 `260.01` tokens/sec；7 条提示的 token 对和关键日志行原样存在于 `docs/EXPLANATION.md` |
| `TestFineTuningAndCli` | 3 | Phi-4 数据配比之和为 `100%`；预训练算力为 `40,320` H100 GPU-days（`1,920 × 21`）；各 QLoRA 配置的有效批大小计算正确；从 `docs/EXPLANATION.md` 解析出的 4 行 Phi-3 QLoRA 损失表在 step `100` 到 `400` 间单调下降；`examples/phi_model_specs.py` 的文本与 `--json` 模式均返回退出码 0 |
| `TestReadmeEvidenceParity` | 3 | 根目录保留小写 `readme.md` 与 `README-CN.md`，且 `docs/EXPLANATION.md` 和 `docs/EXPLANATION_CN.md` 均存在；两份根 README 汇总的所有关键数字都能原样回溯至 `docs/EXPLANATION.md` |

## 离线未测试的范围

- **文章代码清单的 GPU 实跑。** 使用 Intel `AutoRound` 量化 `microsoft/phi-4`、通过 `vllm` 运行 4-bit 推理、双卡 `accelerate` `bf16` 全参数微调以及 `bitsandbytes` / `optimum.gptq` / `autoawq` / `trl` QLoRA 微调均需要 NVIDIA GPU（原始记录使用 `H100` 或 `A100` 80 GB）、Hugging Face 权重下载及仓库外的数据集。
- **私有 CSV 数据集。** Phi-4 全参数微调清单引用了 `/root/Phi3.5_20241031_1question.csv`，该文件不在本仓库中。
- **截图文字识别。** 截图中的实测数值（`images/1.png`、`images/6.png`、`images/8.png`、`images/phi35_sft_gpu.png`、`images/phi35_sft_results.png`、`images/wx-7e259c30c48f.webp`、`images/wx-c70a2cccdf05.webp`）通过人工逐图核对，未由 `test_offline.py` 做 OCR 解析。
