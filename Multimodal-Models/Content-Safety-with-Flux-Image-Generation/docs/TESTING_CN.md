# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明离线测试套件验证的内容、运行命令、每个测试类断言的逻辑，以及需要在线 Azure 或 GPU 环境才能验证的部分。

## 检查项总览

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3.10+ 标准库 | `src/content_safety_flux.py` 及内嵌示例的 Python 语法（`ast.parse`）、默认配置常量、使用桩 HTTP 响应时的最严格模式过滤与输入拦截早停逻辑、章节与素材完整存在，以及中英文 README 与源文件的数字一致 | 在线 Azure AI Content Safety 或 FLUX.2-pro 端点是否接受请求，以及 GPU 虚拟机上的 ComfyUI 实际出图效果 |
| 在线 FLUX.2-pro + Content Safety 运行 | `cd src && python content_safety_flux.py` | Azure AI Content Safety 资源、已关闭内置安全的 Azure AI Foundry FLUX.2-pro 部署、`pip install -r requirements.txt` | 面向真实端点的输入检测、图像生成与输出检测全流程 | 自定义 Blocklist 匹配（`src/content_safety_flux.py` 未接入该参数，详见 [docs/GUIDE_CN.md](GUIDE_CN.md)） |
| 在线文本、图像与视频审核示例 | `python3 sample_analyze_video.py`、`python sample_analyze_image.py`、`python sample_manage_blocklist.py` | Azure AI Content Safety 资源与 `Azure-Samples/AzureAIContentSafety`（`python/1.0.0`） | 使用 Python SDK 实测视频抽帧审核、单图审核与黑名单增删查 | 除 `AI-Content-Safety/sample_data/video.mp4` 以外其他视频的逐帧分值 |
| 在线 FLUX.1 [dev] ComfyUI 演示 | `python main.py --listen 0.0.0.0 --port 8188` | Azure `NC40ads_H100_v5`（NVIDIA H100 NVL 94 GB）或同级 GPU 虚拟机、ComfyUI、下载好的 FLUX.1 权重、Demo 4 工作流需执行 `git lfs pull` | 交互式文生图、局部重绘、Kontext 编辑与产品换背景 | `code.ipynb` 的复现（`Flux/` 目录未附带该 notebook） |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

16 项测试全部在离线环境下运行，不要求安装 `requests` 或 `azure-ai-contentsafety`。`WorkflowLogicWithMockedRequests` 在导入 `src/content_safety_flux.py` 时向 `sys.modules` 注入轻量桩 `requests` 模块，喂入真实的 Azure Content Safety 与 FLUX 响应结构，且只在 `tempfile.TemporaryDirectory()` 内写入临时输出文件。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `CodeStructureAndSyntax` | 3 | 项目下全部 `.py` 文件通过 `ast.parse` 语法检查，且 `src/content_safety_flux.py` 定义了预期的类与函数；`AI-Content-Safety/readme.md` 内嵌的 3 段 Python 脚本通过 `ast.parse`；`requirements.txt` 包含 `requests>=2.28.0` 与 `azure-ai-contentsafety>=1.0.0`，且 `ContentSafetyConfig.API_VERSION`（`2024-09-01`）、`THRESHOLD`（`0`）和 `generate_image_flux` 默认 `size`（`512x512`）与文档一致 |
| `WorkflowLogicWithMockedRequests` | 5 | `check_text_safety` 在四类全 0 时放行，并以 `outputType="FourSeverityLevels"` 和 `timeout=30` 发请求；非零严重度（`Hate=2`、`Violence=2`、`Violence=4`）被拦截；`check_image_safety` 对图像字节做 base64 编码并拦截 `Sexual=2`；输入不安全时 `safe_generate_image` 在输入阶段直接中止，不调用 FLUX 也不写文件；全通过时写入 `safe_*.jpg`，输出被拦截时写入 `BLOCKED_*.jpg` |
| `ChaptersAndAssets` | 4 | 根目录文档、`src/content_safety_flux.py`、`AI-Content-Safety/`（含 4 个样本文件）和 `Flux/` 文件均存在；ComfyUI 工作流文件是合法 JSON 或合法 Git LFS 指针（`size 26843`）；根目录 PNG 与 JPEG 图片具有有效文件头；所有 `docs/*.md` 页面均链接回根 README |
| `EvidenceParity` | 4 | 结果 1 的数字（`2026-02-02`、`512x512`、`1024x1024`、生成耗时与文件大小、`Hate=2`/`Violence=2`/`Violence=4`、11 条 `gambling-blocklist` 词条）与 `docs/GUIDE.md` 一致；结果 2 的数字（`fps = 30`、`sampling_fps = 1`、`Sexual severity: 2`、`TestBlocklist`）与 `AI-Content-Safety/readme.md` 一致；结果 3 的数字（`NC40ads_H100_v5`、`94GB`、`2048`、`512`、`16`、`1024`、`3.11`、`8188`、9 个开源权重模型）与 `Flux/readme.md` 一致；`README.md` 与 `README-CN.md` 均包含 3 个编号问题并对应 3 个编号结果 |

## 未在离线测试中验证的范围

- 对 Azure AI Content Safety（`/contentsafety/text:analyze`、`/contentsafety/image:analyze`、`/contentsafety/text/blocklists/*`）与 Azure AI Foundry `FLUX.2-pro`（`api-version=preview`）的真实 HTTP 调用。
- 图像生成耗时（`512x512` 约 6 秒、`768x768` 约 7 秒、`1024x1024` 约 19 秒）以及 Blocklist 词条修改后最长 5 分钟的生效延迟。
- 使用 `imageio.v3` / `pyav` 解码 `AI-Content-Safety/sample_data/video.mp4`，以及 GPU 显存占用（`nvidia-smi` 截图：`Flux/images/10.png` 为主机 `a100vm` 上 NVIDIA A100 80GB PCIe 的 `20681 MiB` / `81920 MiB`，`Flux/images/4.png` 为 `33109 MiB` / `95830 MiB`；`Flux/readme.md` 写的是 Azure `NC40ads_H100_v5`）。
- 拉取 `Flux/[flux-fill+++flux-redux]+Product+Background+Change.json` 的 26,843 字节 Git LFS 实体并在 ComfyUI 中执行。
