# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明离线测试套件验证了什么、仓库脚本与归档基准结果的对应关系，以及没有 NVIDIA H100/A100 GPU 硬件时无法验证的部分。

## 检查项

| 检查项 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线验证套件 | `python -m unittest discover -s tests -v` | Python 3.10+（仅标准库，无需 GPU 或网络） | `benchmarks/` 与 `torch-compile-tryon/` 全部 7 个 Python 脚本可通过语法解析；脚本文档中记录的模型、步数、种子、编译参数和 CLI 选项与源码 AST 一致；`benchmarks/sglang_test.py` 中的纯标准库函数 `encode_image` 编解码正确；`images/` 下每张图片具有合法 PNG/JPEG 文件头；README 与 `docs/` 全部页面无缺 `alt` 的 `<img>` 且无失效相对链接；核心数字与 `docs/RESULTS.md` 和 `torch-compile-tryon/README.md` 一致 | 新 GPU 环境下的实测耗时或输出图像像素 |
| 根目录 H100 基准脚本 | `cd benchmarks && python diffusers_baseline.py`（或 `vllm_omni_baseline.py`、`diffusers_compile.py`、`sglang_test.py`） | NVIDIA H100/A100 80 GB+、CUDA 12.4+、`diffusers` PR #12987、`Qwen/Qwen-Image-Edit-2511` 权重，外加 `vllm-omni` 或 `30000` 端口的 SGLang 服务 | 目标 GPU 上的端到端推理耗时与输出图片 | 多卡 `TP=2`、`Cache-DiT`、`FA3` 对比 `TORCH_SDPA` 或 Stage-12 LoRA 矩阵（驱动脚本未入库） |
| 并入章节 A100 `torch.compile` 脚本 | `cd torch-compile-tryon && python benchmark_eager.py ...` / `benchmark_compile.py ...` / `benchmark_dynamic_test.py ...` | 24 GB+ 显存 NVIDIA GPU（实测 Azure `Standard_NC24ads_A100_v4`，A100 80 GB PCIe）、`torch==2.5.0`、`diffusers>=0.36.0` | VITON-HD `768x1024` 下 BF16 Eager 与 `torch.compile`（`dynamic=None` 对比 `dynamic=True`）的可复现性 | TensorRT、FlashAttention 2、分辨率缓存切换或 Test3 8 颗扣子提示词扫描 |

## 离线测试

```bash
python -m unittest discover -s tests -v
```

全部 20 项测试仅使用 Python 标准库，不调用 GPU、CUDA 驱动、Azure API 或 Hugging Face 网络接口。

| 测试类 | 数量 | 断言内容 |
|---|---|---|
| `TestBenchmarkScripts` | 7 | `benchmarks/` 下 4 个脚本均存在且通过 `ast.parse`；`diffusers_baseline.py` 保持 `Qwen/Qwen-Image-Edit-2511`、`STEPS=40`、`SEED=1`、`WARMUP_RUNS=2`、`TIMED_RUNS=3` 与 `QwenImageEditPlusPipeline`；`vllm_omni_baseline.py` 在 `cuda` 上以 `bfloat16` 运行 `40` 步与 `SEED=1`；`diffusers_compile.py` 调用 `torch.compile(..., mode="default", dynamic=None)`；`sglang_test.py` 保留 `SERVER_URL="http://localhost:30000"` 且纯函数 `encode_image` 字节编解码无损；图片路径差异（`model.jpg`、`garment_input.jpg`）与 `FluxFillPipeline` 情况已在文档说明；两份 `requirements.txt` 均声明核心依赖 |
| `TestTorchCompileTryonChapter` | 5 | 并入目录 `torch-compile-tryon/` 保留 `README.md`、`README-CN.md`、`requirements.txt`、`LICENSE` 及全部 3 个通过 `ast.parse` 的 `benchmark_*.py`；`benchmark_eager.py` 与 `benchmark_compile.py` 保持 `768x1024`、`40` 步、`guidance_scale=1.0`；`benchmark_compile.py` 设置 `dynamo.config.suppress_errors = True` 且 `--compile_mode` 默认 `"default"`；`benchmark_dynamic_test.py` 保留其 `CONFIG` 与 3 个 `--skip_*` 开关；6 张关键章节图片均存在且非空 |
| `TestImageAssetsAndLinks` | 3 | `images/` 下每张图片均具有合法的 PNG（`\x89PNG\r\n\x1a\n`）或 JPEG（`\xff\xd8\xff`）文件头；`README.md`、`README-CN.md`、`docs/RESULTS.md`、`docs/RESULTS_CN.md`、`docs/TESTING.md`、`docs/TESTING_CN.md` 中每处 `<img>` 均有非空 `alt` 属性；6 个页面的全部相对链接与图片路径均可解析到实际存在的文件或目录 |
| `TestEvidenceNumberParity` | 5 | 单卡各引擎耗时与加速比、`TP=2` 去极值均值计算（`[17.63, 17.74, 17.82, 17.98, 18.11]` → `17.85 s`）、`FA3` 对比 `TORCH_SDPA`（`29.68 s` 对比 `37.65 s`、`PSNR 45.38 dB`）、Stage-12 SSIM 增益与 `15.75x` 比值、`diffusers` batch `1`/`2`/`4` 吞吐（`0.1254`–`0.1256 img/s`）、提示词耗时及 `torch-compile-tryon/` A100 数据在 `README.md`、`README-CN.md`、`docs/RESULTS.md` 与 `torch-compile-tryon/README.md` 之间一致 |

## 原样保留的脚本缺口与未测范围

`benchmarks/` 与 `torch-compile-tryon/` 内的所有文件均保持历史提交原样未改。离线检查确认的已知缺口如下：

- **缺失汇总运行与专项驱动脚本。** 归档快速开始中提到的 `benchmarks/run_all.sh` 并不在仓库中；`vLLM-Omni + Cache-DiT`、`FA3` 对比 `TORCH_SDPA`、`vLLM-Omni TP=2` 以及 2026 年 3 月 1 日 Stage-12 LoRA 矩阵没有独立脚本入库，现有证据为 [`docs/RESULTS_CN.md`](RESULTS_CN.md) 中保存的表格与日志。这些测试的输出图只有 `Cache-DiT` 那张还在 `images/` 里，其余测试用的照片没有再分发授权，输出图不公开。
- **`benchmarks/` 中的图片路径偏差。** `diffusers_baseline.py` 与 `vllm_omni_baseline.py` 读取 `../images/model.jpg` 和 `../images/garment.jpg`，但 `images/` 中实际是 `model_input.jpg` 与 `00736_00.jpg`；`diffusers_compile.py` 与 `sglang_test.py` 读取的 `../images/garment_input.jpg` 同样不存在。在 [中文 README 第 3 步](../README-CN.md#3-运行根目录-h100-基准测试脚本) 已说明运行前先复制对应文件。
- **Pipeline 类与依赖版本锁定偏差。** `benchmarks/diffusers_compile.py` 导入了 `FluxFillPipeline` 并传入 `guidance_scale=4.0`，而非 `QwenImageEditPlusPipeline`；根目录 `requirements.txt` 锁定了 `diffusers==0.32.2`，运行脚本时需改装 `PR #12987`。
- **`torch-compile-tryon/` 中的日志与脚本小差异。** `benchmark_dynamic_test.py` 第 1 行 shebang 前有一个空格，且 `CONFIG` 中 `num_inference_steps=50`、`guidance_scale=6.0`（docstring 记为 `40` 步、`cfg=1.0`）；章节 README 示例日志列出 3 次运行 `56.18 s`、`55.48 s`、`56.35 s` 并将 `55.48 s` 记作平均耗时（算术均值为 `56.00 s`）；`README-CN.md` 有一处图片链接末尾多出一个 `)`。
- **离线未测项。** `tests/test_offline.py` 不执行 GPU 推理、CUDA Graph 捕获、`vllm-omni` 启动、SGLang HTTP 请求或图像 SSIM/PSNR 重算。
