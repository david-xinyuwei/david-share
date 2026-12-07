# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明本仓库离线检查证明了什么、README 中的数字如何对应回代码与已存图片，以及在没有 CUDA GPU 和 SAM 权重时哪些内容没有测到。

## 两类检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3.10+ 标准库（不需要 GPU、OpenCV、PyTorch 或 SAM 权重） | `detect_v13.py` 和 `detect_v11.py` 语法解析通过；CLI 参数与默认值与文档一致；`get_params`、`merge_and_nms`、`nms`、`scale_entities` 正确执行文档记录的阈值和优先级规则；`cc_whitespace_detect` 使用 `connectedComponentsWithStats` 遍历 36 组形态学参数；`images/` 下全部 7 张 PNG 存在且三张原分辨率输出图的尺寸与文档一致（`4344×3266`、`1592×1316`、`4000×3000`）；README 数字与 `docs/EXPLANATION.md` 及均值算术一致 | SAM 2.1 或 SAM 1 在你的机器上能正常安装、下载或在实测图上输出完全相同的掩码 |
| 实机 GPU 推理 | `python detect_v13.py <input.png> -o output/ -m checkpoints/sam2.1_hiera_large.pt` | CUDA GPU（推荐 16 GB+ 显存，实测环境为 NVIDIA A10 24 GB）、PyTorch 2.5.1+、OpenCV、NumPy、源码安装的 SAM 2.1、`sam2.1_hiera_large.pt` 以及输入图纸 | 端到端完成掩码生成、风格估计、建筑轮廓提取、36 组连通域白区搜索，并在你的图纸上写出 `<input>_v13.png` 与 `<input>_v13.json` | 在没有真值标注的新图纸风格上的准确率 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这 16 个测试不调用 GPU、不下载模型权重，也不导入任何第三方包。纯 Python 函数（`get_params`、`merge_and_nms`、`nms`、`scale_entities`）通过 AST 从 [`detect_v13.py`](../detect_v13.py) 和 [`detect_v11.py`](../detect_v11.py) 安全提取并直接执行，不会触发文件顶层的 `cv2`、`numpy` 或 `torch` 导入。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `TestScriptSyntaxAndStructure` | 5 | [`detect_v13.py`](../detect_v13.py) 和 [`detect_v11.py`](../detect_v11.py) 均通过 `ast.parse`；预期的全部流水线函数均已定义；两个脚本的 `parse_args` 参数和默认值与文档一致 |
| `TestPureAlgorithmLogic` | 4 | `get_params` 对 `gray_fill` 和 `line_enclosed` 分别返回不同的 9 项阈值；`merge_and_nms` 抑制高 IoU 重复框、被包含子框和超出建筑框 20 px 边距的噪声并保留独立房间；`cc_whitespace_detect` 遍历 `3 × 3 × 4 = 36` 组参数且调用 `connectedComponentsWithStats` 而非 `floodFill`；`detect_v11.py` 的 `nms` 在重叠时优先保留 `SAM` 而非 `CC`，`scale_entities` 按 `scale` 与 `scale²` 还原坐标和面积 |
| `TestImageAssetsAndDimensions` | 3 | `images/` 下全部 7 张 PNG 均存在且具备合法 PNG 文件头；原分辨率输出图 `HQA1579_v13.png`、`HQA3883_v13.png`、`HQ8507_v13.png` 的 IHDR 尺寸分别为 `4344×3266`、`1592×1316` 和 `4000×3000`；4 张对比面板图均为横版 |
| `TestDocumentationAndEvidenceParity` | 4 | 根目录和 `docs/` 的确切文件名均存在，且中文文档同时链回 `../README-CN.md` 和 `../README.md`；CubiCasa5K 实体数、分辨率、耗时和模型参数量在 `README.md`、`README-CN.md` 和 `docs/EXPLANATION.md` 之间一致；报告的平均精度（~83%）、召回率（~91%）和综合评分（8.5/10）与三张图的算术均值吻合；`detect_v13.py` 写出文档记录的 JSON 字段并在读图失败时抛出 `FileNotFoundError` |

## 离线测试未覆盖的内容

- **SAM 2.1 与 SAM 1 前向推理。** 掩码生成依赖 PyTorch、CUDA、`sam2`（v13）或 `segment_anything`（v11）以及被 `.gitignore` 排除的权重文件。
- **OpenCV 图像处理路径。** `detect_style`、`find_building_outline`、`cc_whitespace_detect` 的实际像素运行与 `draw_results` 依赖 `cv2` 和 `numpy`，在标准库测试套件中只做静态结构核对，不执行像素计算。
- **CubiCasa5K 精度复算。** 仓库保存了标注输出图和对比图，未保存 CubiCasa5K 原图、真值多边形标注、`*_v13.json` 运行日志或 GPT-4o 评分脚本。README 中的评估分值逐字取自 [`docs/EXPLANATION_CN.md`](EXPLANATION_CN.md) 与 [`docs/EXPLANATION.md`](EXPLANATION.md)。
- **纯 CPU 推理。** [`detect_v13.py`](../detect_v13.py) 的 `sam_detect` 无条件包裹了 `torch.autocast("cuda", dtype=torch.bfloat16)`；不修改该行直接在纯 CPU 上运行的行为未经验证。
