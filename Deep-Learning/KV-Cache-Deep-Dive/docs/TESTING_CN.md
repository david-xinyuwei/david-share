# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明本目录中各项检查分别证明了什么、如何运行离线测试、每个测试类断言的内容，以及在没有 GPU 和网络时无法验证的范围。

## 三种检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅 Python 3 标准库 | 目录结构、双语 README 与 `docs/` 链接、所有 Python 脚本的 `ast.parse` 语法、`scripts/kv_cache_calculator.py` 的纯计算公式、Notebook JSON 结构、TurboQuant 脚本与数据文件存在性，以及根 README 与源页面之间的数字一致性 | HuggingFace 在线接口响应或 GPU 运行时表现 |
| HuggingFace 配置计算 | `python scripts/kv_cache_calculator.py Qwen/Qwen3-8B` | Python + `requests`，可 HTTPS 访问 `huggingface.co` | 脚本能拉取在线 `config.json`、自动识别注意力架构并输出每 token 与总 KV Cache 显存 | vLLM 在 GPU 上的实际显存分配 |
| GPU 实测（vLLM、Transformers、TurboQuant） | 见[操作步骤](../README-CN.md#操作步骤)中的命令 | GPU 虚拟机（H100 NVL 95 GB 或 A100 80 GB）、vLLM / Transformers / `lm-eval` 与模型权重 | 在你的硬件与软件版本上的实际显存占用、吞吐与评测分数 | 在不同 GPU 型号、驱动或推理引擎版本上得到相同数值 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这 15 项测试不访问任何外部服务，也不需要 GPU。导入 `scripts/kv_cache_calculator.py` 时，测试会注入轻量级 `requests` 占位模块，确保纯计算函数可以在离线环境下直接执行。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `TopicStructureTests` | 4 | 根目录双语 README（`README.md`、`README-CN.md`）、迁出指南（`docs/EXPLANATION.md`、`docs/EXPLANATION_CN.md`）与测试说明（`docs/TESTING.md`、`docs/TESTING_CN.md`）均存在并链接回根目录 README；三个并入章节及其双语 README 均存在；中英文根 README 均包含 4 个问题与 4 个带页内锚点的结果；根目录与 `docs/` 页面中的所有相对链接和图片目标都在磁盘上存在 |
| `ScriptSyntaxAndCalculatorTests` | 5 | 目录下所有 `.py` 文件均能通过 `ast.parse` 语法解析；`detect_architecture` 能正确区分 GQA、MLA、混合线性注意力与混合 Mamba 配置；`compute_kv_cache` 能复算 Qwen3-8B（144 KiB/token、32K 为 4.5 GiB、128K 为 18.0 GiB、FP8 为 2.25 GiB、514,944 tokens 为 70.72 GiB）和四个 ~30B MoE 模型（3.00 / 1.65 / 0.625 / 0.19 GiB，降幅 45% / 79% / 94%）；缺少 `hybrid_override_pattern` 时抛出 `ValueError` |
| `NotebookAndChapterAssetTests` | 2 | `KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb` 是有效 JSON，包含针对 `gradientai/Llama-3-8B-Instruct-Gradient-1048k`（200 prompts、`max_new_tokens=1000`）的 `HQQ` 和 `quanto`（`nbits=4`）测试单元；`TurboQuant-Sub4bit-KV-Cache-Quantization/scripts/turboquant_accuracy_test.py` 定义了 30 道 MMLU 题、20 道 GSM8K 题及全部 4 种 `kv_cache_dtype` 配置，且 `data/` 下的 19 个结果文件均存在 |
| `EvidenceNumberParityTests` | 4 | `README.md` 与 `README-CN.md` 结果 1–4 引用的全部核心数字，均逐字存在于对应的源页面（`docs/EXPLANATION.md`、`docs/EXPLANATION_CN.md` 及三个章节 README）中 |

## 离线测试未覆盖的范围

- `scripts/kv_cache_calculator.py` 从 `huggingface.co` 在线拉取真实 `config.json`。
- 在 GPU 上重新运行 vLLM 0.19.0 / 0.22.0 推理服务、`lm-eval` v0.4.12（14,042 道 MMLU 题与 1,319 道 GSM8K 题）或 Transformers HQQ/Quanto Notebook。
- 在未执行 Git LFS 拉取的本地克隆中解析 `TurboQuant-Sub4bit-KV-Cache-Quantization/data/` 下的 19 个 LFS JSON 文件内容。
- 运行 `Network-Attached-KV-Cache/readme.md` 中的多轮网络 NVMe 基准测试脚本（该脚本内嵌于章节正文，目录内未附 `generate_multi_turn.json` 数据文件）。
