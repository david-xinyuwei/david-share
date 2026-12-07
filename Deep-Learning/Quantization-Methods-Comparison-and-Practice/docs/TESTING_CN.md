# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../readme.md)

本页说明本目录中每项检查证明了什么、离线测试断言了哪些内容，以及哪些验证必须在 GPU 虚拟机上完成。

## 本目录的检查项

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 章节目录中的 Python 脚本语法合法且常量与文档一致；BitNet、VPTQ、NVFP4 与 4-bit 阈值的计算结果与原文数字相符；`readme.md` 和 `README-CN.md` 中的关键数字都能回到原始章节文件；相对链接与图片路径全部可解析 | GPU 实机吞吐、Hugging Face 模型下载或真实权重上的量化精度 |
| 超低比特环境检查 | `bash Ultra-Low-Bit-Quantization-Experiments/scripts/00_check_environment.sh` | Linux GPU 虚拟机（14B 至少 40 GB 显存，32B 至少 70 GB 显存）及 Python 3.10+ | `nvidia-smi`、显存、磁盘空间（≥100 GB）和核心依赖包（`torch`、`transformers`、`vllm`）在评测前已就绪 | 模型准确率或量化质量 |
| NVFP4 H100 端到端验证 | `python3 NVFP4/end_to_end_nvfp4.py` | NVIDIA GPU（实测为 H100 NVL 94 GB）、CUDA 12.8、`NVFP4/requirements.txt` 依赖、`meta-llama/Llama-3.1-8B-Instruct` 访问权限 | 在本机 GPU 上完成 W4A16/W4A4 量化，并实测 vLLM 吞吐和 `transformers` 纯模型显存压缩 | Blackwell 原生 FP4 Tensor Core 吞吐 |
| 4-bit 阈值评测 | `bash Ultra-Low-Bit-Quantization-Experiments/scripts/phase2_100samples.sh` | NVIDIA A100 80 GB（或同级显存）、`lm-eval`、`bitsandbytes`、Hugging Face 访问 | 复现 `Qwen2.5-0.5B` 至 `32B-Instruct`（原版对比 `unsloth/*-bnb-4bit`）在 `mmlu_abstract_algebra` 0-shot 前 100 题上的准确率 | 其他 MMLU 科目、更大样本量或 AWQ/GPTQ 的表现 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这 16 项测试不访问任何网络端点，不导入任何 GPU 依赖库（`torch`、`vllm`、`llmcompressor`、`transformers`），可在 1 秒内完成。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `TestScriptSyntaxAndConfig` | 5 | `NVFP4/end_to_end_nvfp4.py`、`01_quantize_models.py` 和 `03_analyze_results.py` 均通过 `ast` 语法解析；`end_to_end_nvfp4.py` 固定基础模型 `meta-llama/Llama-3.1-8B-Instruct` 与 16 条校准样本；`01_quantize_models.py` 定义了 6 档 `Qwen2.5` 型号与 `group_size=128`、`bits=4`；`03_analyze_results.py` 定义了 6 档模型规模、`10B` 阈值与 `0.95` 保真度标准；核心 bash 脚本存在且包含预期 CLI 参数 |
| `TestQuantizationFormulas` | 4 | BitNet 2×2 `RoundClip` 示例算得 `gamma=0.4` 和 `[[1, -1], [1, 0]]`；VPTQ 比特公式复算得 1.0、2.0、0.5、3.0 bits/weight 以及 70B 3-bit 模型约 `26.25 GB`；NVFP4 平均存储位数（`4.5` bits/值）及加速/压缩比（`1.49×`、`1.54×`、`2.66×`、`2.35×`）与原文一致；Qwen2.5 4-bit 准确度差值匹配 `-8%` 至 `+1%`，验证 `7B` 损失大于 `3B`，且 ≥95% 保真度首次落在 `14B` |
| `TestEvidenceParity` | 4 | vLLM 0.5.4 全部吞吐与权重显存数字以及 72B `5037.20` 秒调优耗时均存在于 [EXPLANATION.md](EXPLANATION.md)；NVFP4 的 H100 与 Blackwell 数字均存在于 `NVFP4/readme.md`；VPTQ 与阈值实验的数字及日期均存在于 `Ultra-Low-Bit-Quantization-Experiments/readme.md`；`results/fidelity_data.json` 存在且为合法 JSON 列表或完整 Git LFS 指针 |
| `TestRepositoryStructureAndLinks` | 3 | 根目录保留精确文件名 `readme.md` 与 `README-CN.md`；`docs/` 中英文成对页面与章节 README 均存在；根目录 README 对和 `docs/` 页面中所有相对链接与 `<img>` 路径在磁盘上均可解析；关键结果数字在 `readme.md` 与 `README-CN.md` 中一致 |

## 离线测试未覆盖的内容

- **GPU 实机执行与内核选择。** `vLLM` 在当前 CUDA 驱动和 GPU 架构上是否自动选用 `gptq_marlin`、`awq_marlin` 或 `compressed-tensors`，只能在目标 GPU 上实测验证。
- **未入库的原始日志与 Git LFS 对象。** `Ultra-Low-Bit-Quantization-Experiments/readme.md` 引用的 `logs/phase2_*.log` 及 `NVFP4/readme.md` 引用的 `benchmarks.md`、`H100_Test_Results.md` 未提交至仓库。`Ultra-Low-Bit-Quantization-Experiments/results/fidelity_data.json` 由 Git LFS 托管；未执行 `git lfs pull` 时，离线测试仅检查 LFS 指针头完整。
- **历史依赖版本锁定。** `Ultra-Low-Bit-Quantization-Experiments/requirements.txt` 保留了原始章节中冲突的重复版本声明（`lm-eval==0.4.9.2` 与 `0.4.5`；`accelerate==1.3.0` 与 `0.34.0`），本目录整理未改动原章节文件。
