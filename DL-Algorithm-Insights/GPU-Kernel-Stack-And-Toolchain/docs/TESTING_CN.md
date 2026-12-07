# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明本目录中每项检查证明了什么、每个离线测试类断言了哪些内容、各章节脚本如何运行，以及哪些内容未做离线测试。

## 四种检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅 Python 3 标准库 | 根页面、docs 页面、3 个章节目录、5 个章节脚本、29 张关键图片和 2 个数据/LFS 产物均存在；全部 4 个章节 `.py` 脚本通过 `ast.parse` 且保留已记录函数与常量；文章中的确定性公式（Layout 点积、5D 向量宽度、LDS Bank 冲突、E1 几何与视口变换、E1/E2 耗时比、光线-球体与光线-三角形求交、Groq 3 LPX 机架算术）与原文一致；根 README 实现效果列表中的每个数字均能在源文档或章节中找到 | 在真实 GPU 主机上 Blender 渲染或硬件采样一定通过 |
| 软件光栅化与光线追踪（E1–E2） | `python3 scripts/e1_software_rasterizer.py --width 640 --height 480` 与 `python3 scripts/e2_ray_tracer.py --width 320 --height 240 --scene showcase --max-depth 3`（在 `GPU-3D-Rendering-and-Reconstruction/` 内，先创建 `results/e1_rasterizer` 和 `results/e2_raytracer`） | Python 3、`numpy`、`Pillow`（仅需 CPU） | 5 步坐标管线、Edge Function 光栅化、Z-Buffer 和递归光线追踪能在本地渲染立方体与球体场景并写出耗时 JSON | GPU 硬件光栅化单元或 RT Core 的加速倍数 |
| 像素级对比（E3） | `python3 scripts/e3_compare_results.py --img1 results/e1_rasterizer/e1_final_render.png --img2 results/e2_raytracer/e2_match_e1_render.png`（在 `GPU-3D-Rendering-and-Reconstruction/` 内） | Python 3、`numpy`、`Pillow`，以及 E1 与 E2 `match_e1` 渲染图 | 计算 MSE、简化版 SSIM、像素差异分档、差异热力图与三图并排对比 PNG | 像素级 MSE/SSIM 之外的主观画质 |
| Blender EEVEE 对比 Cycles 与 GPU 监控（E4–E5） | `xvfb-run -a blender -b -P scripts/e4_blender_benchmark.py` 与 `bash scripts/e5_gpu_core_monitor.sh idle`（在 `GPU-3D-Rendering-and-Reconstruction/` 内） | Linux GPU 虚拟机、Blender（`bpy`）、`xvfb`、`nvidia-smi`，以及可写的 `/root/rendering-experiments/`（或修改脚本中的 `OUTPUT_DIR`） | 在 GPU 主机上复现 EEVEE 与 Cycles 渲染行为以及 30 秒 `nvidia-smi` 采样 | 跨所有 vGPU 驱动或物理 GPU 型号的兼容性 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这 20 项测试不需要 GPU、不需要联网，也不依赖任何第三方 Python 包。

| 测试类 | 数量 | 断言的内容 |
|---|---:|---|
| `ChapterStructureTests` | 5 | 根目录 `README.md` / `README-CN.md`、`docs/EXPLANATION*.md`、`docs/TESTING*.md`（含指向 `../README-CN.md` 和 `../README.md` 的回链）、3 个章节目录（`Tile-Layout-MLIR-Lowering`、`GPU-3D-Rendering-and-Reconstruction`、`NVIDIA-Groq-LPU-Architecture`）及其 README 与 `requirements.txt`、5 个章节脚本（4 个 `.py` + 1 个 `.sh`）、29 张总览与章节关键配图、以及 2 个数据产物（`e3_results.json`、`e5_idle_gpu.csv`）均存在且有效 |
| `ChapterScriptAstTests` | 4 | 全部 4 个章节 Python 脚本通过 `ast.parse`；`e1_software_rasterizer.py` 定义了 5 步变换、`edge_function`、`rasterize_triangle` 且默认分辨率为 `640x480`；`e2_ray_tracer.py` 定义了带 `intersect` 与 `normal_at` 方法的 `Sphere`、`Triangle`、`Plane` 以及 `trace_ray` 和 `render`；`e3_compare_results.py` 定义了 `compute_mse` 和 `compute_ssim` 且未导入 `skimage`；`e4_blender_benchmark.py` 保留 `WIDTH=1920`、`HEIGHT=1080`、`CYCLES_SAMPLES=256`、`EEVEE_SAMPLES=64` |
| `WorkedFormulaTests` | 6 | `Index = dot(Coord, Stride)` 对 `2x4` 矩阵的 `(1, 2)` 在 `Stride=(4,1)` 下得 `6`、在 `Stride=(1,2)` 下得 `5`；`vectorized_5d` 的 `x = 16 // dtype_size` 对 FP8 得 `16`、对 BF16 得 `8`，128 位拷贝等于 16 字节，32 个 LDS bank 最差冲突将 32 路访问串行成 32 轮；E1 立方体加地面共 12 个顶点和 14 个三角形，重心坐标之和为 1.0，视口变换把 `(0,0)` 映射到 `(320,240)`；E1 分步耗时之和等于 `1346.81 ms`（光栅化占 `96.3%`），E2 展示场景追踪 `76,800` 条主光线（每像素 `60.9 us`），E2/E1 耗时比为 `130x`；光线-球体求交命中 `t=1.0`，Moller-Trumbore 光线-三角形求交命中 `t=2.0`；Groq 3 LPX 机架算术（`256 x 500 MB = 128 GB`、`8 x 150 TB/s = 1.2 PB/s`、第一代 `20 x 16 = 320` 通道、`32 + 32 = 64` 逻辑流）自洽 |
| `EvidenceParityTests` | 5 | 结果 1 到结果 4 的核心数字逐字出现在 `docs/EXPLANATION*.md` 与对应章节 README 中；根 `README.md` 和 `README-CN.md` 的结果编号列表中的每个多位数或小数均能回溯到这些源文件 |

## 哪些内容未做离线测试

- **真实 GPU、ROCm、CUDA 与 Blender 执行。** `tests/test_offline.py` 不运行 ROCm/CUDA kernel、MLIR 编译 pass、Blender 渲染或 `nvidia-smi` 采样。`GPU-3D-Rendering-and-Reconstruction/` 中的 E1–E4 渲染数据来自 2026 年 6 月 15 日首次提交前的 Azure Canada Central `Standard_NV6ads_A10_v5`（A10-24Q vGPU）实测，本次目录合并未重新运行。
- **未拉取 LFS 对象时的原始数据载荷。** `GPU-3D-Rendering-and-Reconstruction/data/e3_results.json`（729 字节）与 `e5_idle_gpu.csv`（2,228 字节）采用 Git LFS 存储；在轻量检出下离线测试检查有效 LFS 指针与字节数，数值一致性对照章节 README 中的完整数据表。
- **厂商公开的芯片规格。** `NVIDIA-Groq-LPU-Architecture/` 汇总截至 2026 年 4 月 10 日的 GTC 2026、NVIDIA、Groq 及 2020 ISCA 公开资料，未在本地实测 LPU 硬件。
