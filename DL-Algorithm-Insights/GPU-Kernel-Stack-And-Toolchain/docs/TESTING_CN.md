# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明本目录中每项检查证明了什么、每个离线测试类断言了哪些内容、各章节脚本如何运行，以及哪些内容未做离线测试。

## 六种检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅 Python 3 标准库 | 根页面、docs 页面、3 个章节目录、5 个章节脚本、29 张关键图片和 2 个数据/LFS 产物均存在；全部 4 个章节 `.py` 脚本通过 `ast.parse` 且保留已记录函数与常量；文章中的确定性公式（Layout 点积、5D 向量宽度、LDS Bank 冲突、E1 几何与视口变换、E1/E2 耗时比、光线-球体与光线-三角形求交、Groq 3 LPX 机架算术）与原文一致；根 README 实现效果列表中的每个数字均能在源文档或章节中找到；对两个实测章节，运行文件存在且能解析，贯穿例子（`[12, 42, 92, 162]`、`C[3,5] = 768`）在原始输出里，推算数字、虚拟机时间和费用与运行文件一致，实现效果列表里的每个数字都在对应结果的运行文件夹里，且没有发布订阅 ID、SSH 目标或 Windows 路径 | 在真实 GPU 主机上 Blender 渲染或硬件采样一定通过，或重新跑 GPU 会得到同样的时间 |
| 软件光栅化与光线追踪（E1–E2） | `python3 scripts/e1_software_rasterizer.py --width 640 --height 480` 与 `python3 scripts/e2_ray_tracer.py --width 320 --height 240 --scene showcase --max-depth 3`（在 `GPU-3D-Rendering-and-Reconstruction/` 内，先创建 `results/e1_rasterizer` 和 `results/e2_raytracer`） | Python 3、`numpy`、`Pillow`（仅需 CPU） | 5 步坐标管线、Edge Function 光栅化、Z-Buffer 和递归光线追踪能在本地渲染立方体与球体场景并写出耗时 JSON | GPU 硬件光栅化单元或 RT Core 的加速倍数 |
| 像素级对比（E3） | `python3 scripts/e3_compare_results.py --img1 results/e1_rasterizer/e1_final_render.png --img2 results/e2_raytracer/e2_match_e1_render.png`（在 `GPU-3D-Rendering-and-Reconstruction/` 内） | Python 3、`numpy`、`Pillow`，以及 E1 与 E2 `match_e1` 渲染图 | 计算 MSE、简化版 SSIM、像素差异分档、差异热力图与三图并排对比 PNG | 像素级 MSE/SSIM 之外的主观画质 |
| Blender EEVEE 对比 Cycles 与 GPU 监控（E4–E5） | `xvfb-run -a blender -b -P scripts/e4_blender_benchmark.py` 与 `bash scripts/e5_gpu_core_monitor.sh idle`（在 `GPU-3D-Rendering-and-Reconstruction/` 内） | Linux GPU 虚拟机、Blender（`bpy`）、`xvfb`、`nvidia-smi`，以及可写的 `/root/rendering-experiments/`（或修改脚本中的 `OUTPUT_DIR`） | 在 GPU 主机上复现 EEVEE 与 Cycles 渲染行为以及 30 秒 `nvidia-smi` 采样 | 跨所有 vGPU 驱动或物理 GPU 型号的兼容性 |
| H100 运行（结果 5） | `python3 tiny_graph.py "1,2,3,4" "5,6,7,8" "9,10,11,12"` 以及 [`H100-PyTorch-Operator-to-Kernel/`](../H100-PyTorch-Operator-to-Kernel/README-CN.md#操作步骤) 的 `run_*.sh` 脚本 | 装有 NVIDIA GPU、CUDA 12.8 和 PyTorch 2.11.0 的 Linux；完整运行用的是 Azure `Standard_NC40ads_H100_v5` | 在你的 GPU 上复现结果 5 的算子、Kernel、CUDA Graph 与 torch.compile 行为，以及 CuTe DSL 的形状影响 | 在其他 GPU 或另一次开机上得到与发布相同的时间 |
| MI300X 运行（结果 6） | `bash /work/src/cenv.sh`，然后运行 [`MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/`](../MI300X-FlyDSL-GEMM-and-PyTorch-Kernels/README-CN.md#操作步骤) 的 `python3 example_32x32x32.py`、`bench.py`、`linear_768.py`、`decoder_layer.py` 和 `rocgdb … gdb_step.py` | 带 Docker 和 ROCm 7.2.4 容器的 gfx942 GPU；这些运行用的是 Azure `Standard_ND96isr_MI300X_v5` Spot | v0 与 hipBLASLt 的 `C[3,5] = 768`、教程基准、workgroup 落点、decoder 层和结果 6 的寄存器追踪 | 在其他 GPU、虚拟机或 ROCm 版本上得到与发布相同的时间 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这 40 项测试（`tests/test_offline.py` 中 20 项，`tests/test_measured_chapters.py` 中 20 项）不需要 GPU、不需要联网，也不依赖任何第三方 Python 包。

| 测试类 | 数量 | 断言的内容 |
|---|---:|---|
| `ChapterStructureTests` | 5 | 根目录 `README.md` / `README-CN.md`、`docs/EXPLANATION*.md`、`docs/TESTING*.md`（含指向 `../README-CN.md` 和 `../README.md` 的回链）、3 个章节目录（`Tile-Layout-MLIR-Lowering`、`GPU-3D-Rendering-and-Reconstruction`、`NVIDIA-Groq-LPU-Architecture`）及其 README 与 `requirements.txt`、5 个章节脚本（4 个 `.py` + 1 个 `.sh`）、29 张总览与章节关键配图、以及 2 个数据产物（`e3_results.json`、`e5_idle_gpu.csv`）均存在且有效 |
| `ChapterScriptAstTests` | 4 | 全部 4 个章节 Python 脚本通过 `ast.parse`；`e1_software_rasterizer.py` 定义了 5 步变换、`edge_function`、`rasterize_triangle` 且默认分辨率为 `640x480`；`e2_ray_tracer.py` 定义了带 `intersect` 与 `normal_at` 方法的 `Sphere`、`Triangle`、`Plane` 以及 `trace_ray` 和 `render`；`e3_compare_results.py` 定义了 `compute_mse` 和 `compute_ssim` 且未导入 `skimage`；`e4_blender_benchmark.py` 保留 `WIDTH=1920`、`HEIGHT=1080`、`CYCLES_SAMPLES=256`、`EEVEE_SAMPLES=64` |
| `WorkedFormulaTests` | 6 | `Index = dot(Coord, Stride)` 对 `2x4` 矩阵的 `(1, 2)` 在 `Stride=(4,1)` 下得 `6`、在 `Stride=(1,2)` 下得 `5`；`vectorized_5d` 的 `x = 16 // dtype_size` 对 FP8 得 `16`、对 BF16 得 `8`，128 位拷贝等于 16 字节，32 个 LDS bank 最差冲突将 32 路访问串行成 32 轮；E1 立方体加地面共 12 个顶点和 14 个三角形，重心坐标之和为 1.0，视口变换把 `(0,0)` 映射到 `(320,240)`；E1 分步耗时之和等于 `1346.81 ms`（光栅化占 `96.3%`），E2 展示场景追踪 `76,800` 条主光线（每像素 `60.9 us`），E2/E1 耗时比为 `130x`；光线-球体求交命中 `t=1.0`，Moller-Trumbore 光线-三角形求交命中 `t=2.0`；Groq 3 LPX 机架算术（`256 x 500 MB = 128 GB`、`8 x 150 TB/s = 1.2 PB/s`、第一代 `20 x 16 = 320` 通道、`32 + 32 = 64` 逻辑流）自洽 |
| `EvidenceParityTests` | 5 | 结果 1 到结果 4 的核心数字逐字出现在 `docs/EXPLANATION*.md` 与对应章节 README 中；根 `README.md` 和 `README-CN.md` 结果编号列表 6 项中的每个多位数或小数均能回溯到各自的源文件，结果 5 和 6 对应两个实测章节的 README |
| `ChapterFileTests`（`test_measured_chapters.py`） | 4 | 两个实测章节都有 `README.md`、`README-CN.md`、配图、`runs/runs.json`、`.gitattributes` 和 `.gitignore`；`runs.json` 里列出的每个运行文件夹都存在且含脚本；全部 55 个 `.py` 运行文件通过 `ast.parse`；每个 JSON 和 CSV 运行文件都能解析且不是 Git LFS 指针；四个章节页面的每个相对链接都能打开 |
| `RunningExampleTests` | 5 | `y = x * w + 2` 在 `result.json` 里得到 `[12, 42, 92, 162]`；重放输出里有那三行、形状错误和四行 `[22., 42., 62., 82.]`；`ex32.log` 里有 `C[3,5] = 768.0`、`C[0,0] = 32.0` 和 `C[31,31] = 32768.0`，`ex256.log` 里 `4608` 和 `12582912` 出现三次，`run_real.log` 里有 `196608.0`；rocgdb 单步表有 43 行，第 5 号 lane 在第 17 行后为 384、第 22 行后为 768，第 30 行把 `0x44400000`（768.0）存到偏移 404；hipBLASLt 的计数器在 4 个 workgroup 上给出 `SQ_WAVES` 16 和 `SQ_INSTS_MFMA` 20 |
| `DerivedFigureTests` | 4 | H100 上：字节数、结果 4 各表的每个带宽（字节数 ÷ Kernel 时间）、93%、135 倍、15.9%、40%、加速 1.41、1.74、3.1、4.1、1.66 和 1.67 倍、变慢 2.2 倍、合计 2.01 µs 和 372.5 µs、差值 48.3 µs、计时文件里每次调用的范围 153.31 至 153.4 µs 和 368.43 至 368.74 µs，以及 `reduce_overhead#3` 里 4 个拷贝 Kernel 共 182.55 µs；MI300X 上：由 `2 × 8192 × 9728 × 8192` ÷ 时间得到的 TFLOPS、1,216 = 32 × 38 = 4 × 304 个 workgroup、359,936 ÷ 256 = 1,406、69% 和 77%、第 101 个元素和第 305 个 workgroup，以及教程记录过的每个用例都在其记录的 10% 以内 |
| `TimeAndCostTests` | 3 | 两个 `runs.json` 里每次运行和合计的秒数、分钟数和费用都能由开关机时间戳和目录价重新算出；两种语言“耗时与费用”表的费用列与 `runs.json` 一致，页面引用了目录价、6,061 秒以及 MI300X 各行舍入后相加的 22.38 美元；12 月 3 日下午那次运行的最后一步（`run.log` 里的 `STEP done 08:59:07`，UTC）比虚拟机释放早 8.1 分钟 |
| `EvidenceTraceTests` | 3 | 两种语言里各章节实现效果列表和每个结果小节的每个数字，要么在 `runs.json` 为该结果列出的运行文件夹的文本文件里，要么是另一个结果从自己的文件夹引用的数字，要么是上面核对过的推算数字，要么是标注了出处的 H100 NVL 规格 3,900 GB/s；证据索引不包含原始探测采样、Chrome trace 和版本清单，因为它们数以千计的数值会让打错的数字碰巧匹配上；中英文的实现效果列表数字相同 |
| `PrivacyTests` | 1 | 任何章节文本文件里都没有订阅路径或 GUID（一个 TorchDynamo 事件 id 除外）、`用户@地址` 形式的 SSH 目标和 Windows 路径；客户名和虚拟机主机名在每次发布前由本仓库之外的扫描检查，所以测试文件里不列出它们 |

## 哪些内容未做离线测试

- **真实 GPU、ROCm、CUDA 与 Blender 执行。** `tests/test_offline.py` 不运行 ROCm/CUDA kernel、MLIR 编译 pass、Blender 渲染或 `nvidia-smi` 采样。`GPU-3D-Rendering-and-Reconstruction/` 中的 E1–E4 渲染数据来自 2026 年 6 月 15 日首次提交前的 Azure Canada Central `Standard_NV6ads_A10_v5`（A10-24Q vGPU）实测，本次目录合并未重新运行。
- **未拉取 LFS 对象时的原始数据载荷。** `GPU-3D-Rendering-and-Reconstruction/data/e3_results.json`（729 字节）与 `e5_idle_gpu.csv`（2,228 字节）采用 Git LFS 存储；在轻量检出下离线测试检查有效 LFS 指针与字节数，数值一致性对照章节 README 中的完整数据表。
- **厂商公开的芯片规格。** `NVIDIA-Groq-LPU-Architecture/` 汇总截至 2026 年 4 月 10 日的 GTC 2026、NVIDIA、Groq 及 2020 ISCA 公开资料，未在本地实测 LPU 硬件。
- **重新跑 H100 与 MI300X 的测量。** `tests/test_measured_chapters.py` 读取 2026 年 12 月 2 日至 8 日发布的运行文件，不运行任何 GPU 代码。结果 5 和 6 的时间各来自一台虚拟机，在两次开机之间会变；各章节的操作步骤可以重复这些运行。
