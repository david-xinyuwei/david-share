# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明仓库里的离线检查能验证什么、怎么运行、每个测试类的具体断言，以及哪些验证必须依赖真实的 Azure GPU 环境。

## 检查项总览

| 检查项 | 命令 | 运行依赖 | 能证明 | 不能证明 |
|---|---|---|---|---|
| 离线单元测试 | `python -m unittest discover -s tests -v` | 仅 Python 标准库 | 全部 9 个合并章节目录和 README 均存在；全部 17 个以上 `.py` 文件语法正确，且 `OAI-OSS-on-Azure/fine-tune-transfomers.ipynb` 为合法 JSON；`fair_benchmark.py` 分页常量与纯辅助函数逻辑正确；LFS 指针或 JSON/CSV 产物格式完整；主 README 结果列表中的每个数字都能回到章节或 `docs/` 原文，且由 3 次原始数据重算的均值与比率吻合 | GPU 核函数实际速度、vLLM/SGLang 运行时兼容性，或真实 Azure VM 行为 |
| Eager 与 CUDAGraph 注意力基准 | `python scripts/benchmark_vllm.py`、`scripts/benchmark_batch_sweep.py`、`scripts/benchmark_advanced.py`、`scripts/robust_test.py` | NVIDIA GPU（A100、H100 或 RTX Pro 6000）+ `vllm`、`flashinfer`、`flash-attn` | 目标 GPU 与软件版本下 `FLASHINFER` 和 `FLASH_ATTN` 的实时吞吐差异 | 其他模型尺寸或新版引擎的行为 |
| H100 Qwen3-32B-FP8 基准 | `python3 scripts/bench_0112.py --url http://localhost:8088 --model /models/Qwen3-32B-FP8` | Azure NC40ads_H100_v5 + Docker `vllm/vllm-openai:v0.11.2` + `Qwen/Qwen3-32B-FP8` | 并发 1 到 512 条件下运行中 vLLM 服务的实时 QPS、TTFT 与吞吐 | 多节点、BF16 或长上下文场景 |
| 各章节实测（PD 分离、Qwen3-235B、Qwen-Reranker、OAI-OSS、Fara-7B） | 各章节目录内的命令 | 1 到 4 卡 Azure H100 NVL VM（`OAI-OSS-on-Azure` 另含 A10/CPU VM） | 对应章节推理引擎、模型与服务栈的实时运行结果 | 跨节点 RDMA 扩展（`Disaggregated-LLM-Inference/` 未做多节点实测） |

## 离线单元测试

```powershell
python -m unittest discover -s tests -v
```

全部 19 项测试不依赖 GPU、网络、Azure 权限或任何第三方库。2026-12-09 在一台 Windows 虚拟机上用 Python 3.13 实测：上面的命令运行 3 次，从启动到退出用了 0.24 到 0.26 秒，unittest 报告 0.12 到 0.13 秒。

| 测试类 | 测试数 | 断言内容 |
|---|---|---|
| `TestRepositoryLayout` | 4 | 根目录 `README.md` / `README-CN.md` 和全部 4 份 `docs/` 文档存在且非空；全部 9 个合并章节目录及其 README（含嵌套的 `Qwen3.5-122B-Azure-vs-AWS-Benchmark/`）存在；中英文主 README 均链接了全部章节目录和 `docs/` 页面；每份 `docs/` 页面都链回主 README |
| `TestPythonSyntaxAndStructure` | 3 | 项目下全部 `.py` 文件（根目录与各章节，至少 17 个文件）通过 `ast.parse`；`fair_benchmark.py` 在不导入 `torch` 的前提下具备文档记录的常量（`BATCH_SIZE=32`、`SEQ_LEN=512`、`NUM_HEADS=32`、`NUM_KV_HEADS=8`、`HEAD_DIM=128`、`PAGE_SIZE=256`，每序列 2 页、总计 64 页、4:1 GQA 头比）和 5 个基准函数；`OAI-OSS-on-Azure/fine-tune-transfomers.ipynb` 为合法 JSON、含 52 个单元格并配置 `openai/gpt-oss-20b` 与 `Mxfp4Config(dequantize=True)` |
| `TestPureScriptHelpers` | 3 | 通过 AST 从 `scripts/bench_0112.py` 和 `scripts/full_bench.py` 提取的 `generate_prompt` 对 0、128、1,024 和 10,240 tokens 精确返回 `4 * tokens` 字符长度；`scripts/benchmark_batch_sweep.py` 仅用标准库即可导入，保持 `BATCH_SIZES=[1, 2, 4, 8, 16, 32, 64, 128]` 与 `RUNS_PER_CONFIG=3`，且 `print_summary` 正确标出交叉点；`scripts/benchmark_advanced.py` 与 `scripts/robust_test.py` 包含文档记录的测试配置 |
| `TestResultsArtifacts` | 3 | `results/` 下的 7 个文件（`a100_*.json`、`h100_results.json`、`rtx6000_*.json`）均为合法 Git LFS 指针（含 `sha256` OID 与正数 size）或合法 JSON 对象；`Qwen-Reranker/h100_reranker_test_results_20250922_063411.csv` 为合法 Git LFS 指针或含预期表头的 CSV；`requirements.txt` 列出 `vllm`、`torch`、`flashinfer` 与 `flash-attn` |
| `TestEvidenceNumberParity` | 4 | 从 `docs/EXPLANATION.md` 内嵌的 3 次原始 JSON 重算 RTX Pro 6000 均值（`2,644` / `2,620`、`2,290` / `2,096`、`8,723` / `9,100`）与幅度（`+0.9%`、`+9.3%`、`-4.1%`）吻合；关键推导比率（A100 `2.65x`/`2.44x`/`+15.4%`、H100 FA2 `+7.5%`/`-40%` TTFT、PD `-52%`/`-85%` P99 ITL）算术一致；`README.md` 编号结果列表中的所有多位数与小数均出现在 `docs/EXPLANATION.md` 或对应章节原文中；各章节核心指标逐字存在于该章节 README 中 |
| `TestBilingualAndLinkIntegrity` | 2 | `README.md` 与 `README-CN.md` 的编号问题数与编号结果数一一对应；两个主 README 中的全部相对链接与 `<img>` 路径在磁盘上都真实存在 |

## 离线测试未覆盖的范围

- **GPU 执行与核函数计时**：`fair_benchmark.py`、`scripts/*.py` 及各章节服务端/压测脚本都需要 NVIDIA GPU（`A100`、`H100 NVL` 或 `RTX PRO 6000 Blackwell`）、CUDA 与对应的推理引擎（`vllm`、`flashinfer`、`flash-attn`、`sglang`、`ai-dynamo`、`nixl`）。
- **未拉取 LFS 时的实体文件内容**：在 sparse checkout 中，`results/*.json` 和 `Qwen-Reranker/h100_reranker_test_results_20250922_063411.csv` 可能以 Git LFS 指针存在。离线测试在指针状态下校验指针规范，拉取实体后自动解析 JSON/CSV。
- **外部链接与实时 Azure 资源**：文档中的外部 URL、Docker Hub / Hugging Face 下载、Kubernetes PD 部署以及跨节点 RDMA 网络均不在 `tests/test_offline.py` 范围内。
