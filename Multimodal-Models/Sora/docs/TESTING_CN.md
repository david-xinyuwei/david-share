# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明 `Multimodal-Models/Sora` 的离线测试验证了什么、如何运行，以及在没有真实 Azure OpenAI `sora-2` 部署的情况下哪些内容未被测试。

## 两种检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 标准库（无需联网，无需 Azure 账号） | 两章文件与图片齐全；`azure-api/sora_client.py` 与 `azure-api/demo.py` 语法有效；`SoraVideoClient` 构造的 v1 路由、请求头、请求体、轮询间隔、异常重抛与 8192 字节流式下载符合约定；`demo.py` 时长映射与跳过/下载分支正确；根 README 实现效果列表里的每个数字都逐字存在于 `azure-api/` 或 `theory/` 中 | 真实 Azure OpenAI `sora-2` 端点是否接受请求或能否生成有效 MP4 视频 |
| 真实交互演示 | `cd azure-api && pip install -r requirements.txt && python demo.py` | 已部署 `sora-2` 的 Azure OpenAI 资源、API Key、v1 Base URL，以及 `requests>=2.31.0` | 在你自己的订阅中完成视频生成、状态轮询、MP4 下载（`original_video.mp4`）与改编（`remixed_video.mp4`）的端到端调用 | 其他订阅或区域的画面效果与生成耗时 |

## 离线测试

在 `Multimodal-Models/Sora` 目录下运行：

```bash
python -m unittest discover -s tests -v
```

这 19 项测试不发起任何网络请求。如果当前 Python 环境未安装 `requests`，测试套件会用标准库注册一个最小替身模块提供 `requests.exceptions.HTTPError`，并在加载后的 `sora_client` 模块上直接 mock `requests.post` 与 `requests.get`。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `ChapterStructureAndSyntax` | 4 | `azure-api/` 与 `theory/` 下的全部预期文件存在且非空；`theory/images/` 下的三张示意图具有合法 PNG 或 JPEG 文件头；`azure-api/requirements.txt` 固定为 `requests>=2.31.0`；`sora_client.py` 与 `demo.py` 可通过 `ast` 解析并定义了文档声明的方法与函数；`docs/TESTING.md` 与 `docs/TESTING_CN.md` 存在且回链根 README |
| `SoraVideoClientBehavior` | 8 | `__init__` 去除 `base_url` 末尾斜杠并设置 `Content-Type` 与 `api-key` 请求头；`create_video` 向 `/videos` 发送默认参数 `model="sora-2"`、`size="720x1280"`、`seconds="4"` 并透传自定义参数；`create_video` 在 JSON 与纯文本错误响应下打印状态与内容并重新抛出 `HTTPError`；`remix_video` 向 `/videos/{id}/remix` 提交 `{"prompt": ...}`；`get_status` 调用 `GET /videos/{id}`；`wait_until_complete` 按默认 20 秒 `check_interval` 轮询 `queued` -> `in_progress` -> `completed`；遇到 `failed` 或 `cancelled` 时直接返回 `None`；`download_video` 以 `stream=True` 和 `chunk_size=8192` 流式写入 `GET /videos/{id}/content` |
| `InteractiveDemoLogic` | 4 | `get_user_input` 将 `"1"`、`"2"`、`"3"`、空输入和非法输入分别映射为 `"4"`、`"8"`、`"12"`、`"4"`、`"4"`；`demo.create_video` 使用 `size="720x1280"` 并保存 `original_video.mp4`；轮询失败时返回 `(None, None)` 且不触发下载；`demo.remix_video` 在空提示词时跳过改编，输入提示词时保存 `remixed_video.mp4` |
| `EvidenceNumberParity` | 3 | `azure-api/README.md` 与 `azure-api/sora_client.py` 包含文档记录的分辨率、时长、5 种状态值、轮询间隔（`20`）、下载块大小（`8192`）、并发上限（`2`）与保留时长（`24`）；`theory/readme.md` 包含引用的架构数字（`1080p`、`15 s`、`1到4秒`、`20～30`、`8x8`、`16x16`、`2到4帧`、`1920×1080`、`1080×1920`、`2048×858`、`2020`、`Video-VAE`、`DiT`、`ViT`）；`README.md` 与 `README-CN.md` 实现效果编号列表里的所有数字均逐字出现在 `azure-api/` 或 `theory/` 中 |

## 未测试的范围

- 本测试套件未发起任何实时 Azure OpenAI `sora-2` 调用；服务端字段变化、配额限制、内容审核与生成耗时需在你自己的部署上运行 `azure-api/demo.py` 验证。
- [`azure-api/README.md`](../azure-api/README.md) 中的 4 个示例视频链接为占位符（`<resource-id>`），并非可下载资源。
- [`theory/readme.md`](../theory/readme.md) 是中文架构原理文章，不含可执行的训练或推理代码。
