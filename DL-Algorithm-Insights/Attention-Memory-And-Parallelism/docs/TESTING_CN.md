# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明本目录每项检查证明了什么、每个离线测试类断言的内容、各章节脚本如何运行，以及哪些内容未在离线测试中覆盖。

## 四项检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 根页面、文档页、3 个子章节目录、4 个章节脚本、关键配图和结果产物均存在；每个章节 `.py` 文件可通过 `ast.parse` 且保留文档记录的常量；文章中的确定性算例（KV 容量、SHUFFLE 5D 寻址、MiMo-V2.5-Pro 非对称补零与 TP8 scale 分块、TP/EP 教学模型、CSA/HCA 压缩比）复算一致；根 README 结果清单中的每个数字均来自对应源文档或子章节 | GPU 基准在新驱动或新硬件上的实测耗时 |
| 5D 配图重绘 | `python scripts/make_figures.py`（在 `KV-Cache-5D-Layout/` 内运行） | `matplotlib>=3.7` | `KV-Cache-5D-Layout/images/` 下的 5 张图可从 `T=4, D=4, X=2` 完整重新生成 | SGLang 在 ROCm 运行时的真实 kernel 选择 |
| CSA + HCA 独立基准 | `python3 -u scripts/standalone_csa_benchmark.py --output data/csa_benchmark_results.json`（在 `Long-Context-Efficient-Attention/` 内运行） | CUDA GPU（原测使用 H100 NVL 95 GB）、`torch==2.7.0`、`pillow>=10.4.0` | 在 `1K` 到 `128K` 序列长度上，原生 PyTorch 实现的 CSA（`m=4`、`top-k=64`）与 HCA（`m'=64`）相对于 `F.scaled_dot_product_attention` 的压缩比与前向耗时趋势 | DeepSeek-V4 端到端精度、滑动窗口或重叠压缩器开销 |
| Gated DeltaNet 核基准 | `python3 scripts/gdn_kernel_benchmark.py --output results/benchmark_results.json`（在 `Gated-DeltaNet-Linear-Attention/` 内运行） | CUDA GPU（原测使用 H100 NVL 95 GB）、`torch`、`flash-attn`、`fla`、`triton` | `flash_attn_func`、`chunk_gated_delta_rule` 和 `fused_recurrent_gated_delta_rule` 在 `1,024` 到 `131,072` 长度上的前向中位延迟与峰值显存 | Qwen3.5 端到端服务吞吐或精确检索质量 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这 20 项测试不需要 GPU、不需要联网，也不安装任何第三方 Python 包。2026-12-09 在一台 Windows 虚拟机上用 Python 3.13 实测：上面的命令运行 3 次，从启动到退出用了 0.17 到 0.21 秒，unittest 报告 0.048 到 0.051 秒。

| 测试类 | 数量 | 断言的内容 |
|---|---:|---|
| `ChapterStructureTests` | 5 | 根目录 `README.md` / `README-CN.md`、`docs/EXPLANATION*.md`、`docs/TESTING*.md`、3 个子章节目录（`KV-Cache-5D-Layout`、`Long-Context-Efficient-Attention`、`Gated-DeltaNet-Linear-Attention`）及其双语 README 与 `requirements.txt`、全部 4 个章节 `.py` 脚本、13 张总览及章节关键配图、以及 2 个基准 JSON/LFS 产物均存在且有效 |
| `ChapterScriptAstTests` | 4 | 全部 4 个章节 Python 文件均通过 `ast.parse`；`make_figures.py` 定义 `T, D, X = 4, 4, 2` 与 5 个绘图函数；`standalone_csa_benchmark.py` 定义 `StandardAttention`、`CompressedSparseAttention`、`HeavilyCompressedAttention` 且默认参数为 `dim=512`、`n_heads=8`、`compress_ratio=4/64`、`topk=64`；`gdn_kernel_benchmark.py` 定义 `SEQ_LENS`（`1024` 至 `131072`）、`NUM_HEADS=16`、`HEAD_DIM=128`、`BATCH_SIZE=1`、`WARMUP_ITERS=5`、`BENCH_ITERS=20` 与 3 个基准函数 |
| `WorkedFormulaTests` | 6 | 32 层 128K token 8 KV head `head_dim=128` 的 KV cache 等于 `16 GiB`（BF16）和 `8 GiB`（FP8）；SHUFFLE 5D 的 `X = 16 / bytes` 得出 `16`（FP8）和 `8`（BF16），`page_size=64, head_dim=192` 下得到 K `[B, H, 12, 64, 16]` 和 V `[B, H, 4, 192, 16]`；最小算例 `T=4, D=4, X=2` 的 5D 排布在地址 0–3 放置 `(t0,d0), (t0,d1), (t1,d0), (t1,d1)` 且保留全部 16 个元素；MiMo-V2.5-Pro 的 `192/128` 补零算术得出 `33.33%`（V）与 `16.67%`（K+V）、TP8 每卡 fused-QKV 为 `3,392` 行、FP8 scale 分块行数为 `216` 对扁平化 `212`、EP32 每卡 `12` 个专家；Ring AllReduce `2(P-1)/P` 给出 `1.00 / 1.50 / 1.75 / 1.875` 且 `EP/TP = k/2` 在 `k=2` 处相交；CSA（`m=4`）与 HCA（`m'=64`）在 1M token 下分别为 `250,000` 和 `15,625` 条，128K 下压缩比为 `64×` 与 `1024×`（`4.19 MB` / `0.26 MB` 对比 `268.44 MB`） |
| `EvidenceParityTests` | 5 | 结果 1 到结果 4 的关键数字在中英文 `docs/EXPLANATION*.md` 及三个子章节 README 中原样存在；根 `README.md` 结果清单中的每个多位数或小数均可在上述源文档中查到 |

## 离线测试不覆盖的内容

- **GPU 实跑。** `standalone_csa_benchmark.py` 在无 CUDA GPU 时会直接抛出 `RuntimeError`；`gdn_kernel_benchmark.py` 需要 CUDA 上的 `flash-attn`、`fla` 和 `triton`。两者均已在原测试日期（CSA/HCA 为 2026 年 5 月，Gated DeltaNet 为 2026 年 3 月 1 日）于 Azure `Standard_NC40ads_H100_v5`（1 × NVIDIA H100 NVL 95 GB）实测完成，本轮目录合并未重新执行。
- **未拉取 Git LFS 时的原始 JSON 正文。** 轻量检出时 `Long-Context-Efficient-Attention/data/csa_benchmark_results.json` 与 `Gated-DeltaNet-Linear-Attention/results/benchmark_results.json` 为 Git LFS 指针；离线套件校验指针格式或 JSON 可解析性，数值一致性以各子章节 README 表格为准。
- **ROCm / SGLang 运行时与 MiMo-V2.5-Pro 集群拉起。** `docs/EXPLANATION.md` 与 `KV-Cache-5D-Layout/` 溯源公开 SGLang 代码（`878fff156`）及公开 MiMo-V2.5-Pro `config.json` / SGLang PR `#23808`，`tests/test_offline.py` 不启动集群。
