# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md)（[English README](../README.md)）

本页说明本仓库里离线测试与联调检查分别验证了什么、如何运行，以及哪些内容尚未在本仓库中实测。

## 检查项总览

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线单元测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3.12+ 标准库 | `server/` 下全部 7 个 Python 文件语法正确；配置默认值与环境变量覆盖；Opus 60 ms 分帧与尾部补零逻辑；WAV 头封装与 Whisper 语言码归一化；STT 两轮回退与 TTS 请求结构；8 种情绪校验与 LLM 异常回退；XiaoZhi WebSocket 状态机与 20 条历史上限；打包资产与 README 数字一致性 | Azure 是否接受真实请求、`libopus` 真实编解码音质，或 StackChan 真机是否连通 |
| 服务健康检查 | `curl http://localhost:8080/api/health` | 已启动的 `server/main.py`（`libopus` + `requirements.txt` + `az login`） | FastAPI 服务在 `8080` 端口启动并返回 `status: "ok"` 与版本 `0.1.0` | Azure OpenAI 的 STT、LLM 或 TTS 部署是否可用 |
| WebSocket 冒烟客户端 | `python server/test_client.py --url ws://localhost:8080/xiaozhi/v1/` | 运行中的服务端 + `libopus` + `websockets` + `opuslib` + Azure OpenAI 部署 | `/xiaozhi/v1/` 完成 `hello` 握手并接收 2.0 秒 440 Hz 正弦波切出的 34 帧 Opus；若 STT 返回非空文本则走完 STT -> LLM -> TTS 链路 | 真人语音识别效果（440 Hz 纯正弦波可能被 STT 识别为空，服务端会直接复位而不发 TTS） |
| 浏览器语音演示 | 用 TLS 启动 `uvicorn` 后打开 `https://<host>:3003/` | 运行中的 HTTPS 服务 + Azure OpenAI 部署 + 浏览器麦克风 | `POST /api/voice` 接收 16 kHz WAV 上传并返回 STT 文本、LLM 回复、情绪与 24 kHz base64 PCM 播放 | XiaoZhi WebSocket 帧交互或 StackChan 真机兼容性 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

[`tests/test_offline.py`](../tests/test_offline.py) 中的 27 项测试只依赖 Python 标准库，不发起网络请求，不需要 Azure 凭据、`libopus` 动态库或硬件设备。由于 `server/` 下的模块在导入时会引用第三方库（`dotenv`、`opuslib`、`httpx`、`openai`、`azure.identity`、`fastapi`、`websockets`），测试夹具通过 `unittest.mock.patch.dict(sys.modules, ...)` 注入临时内存桩，直接加载并执行 `server/` 中的真实源码。

| 测试类 | 数量 | 断言内容 |
|---|---|---|
| `ServerSyntaxAndStructure` | 4 | `server/` 下全部 7 个 Python 文件通过 `ast.parse`；`server/main.py` 声明了版本 `0.1.0`、`MAX_UPLOAD_BYTES = 10 MiB`、`ASYNC_TIMEOUT = 30` 及全部 4 个路由（`/api/health`、`/`、`/api/voice`、`/xiaozhi/v1/`）；`server/xiaozhi_handler.py` 定义了 4 个 `State` 值（`idle`、`listening`、`thinking`、`speaking`）、1,920 字节最小 PCM 门槛和 20 条历史上限；`server/requirements.txt` 列出 8 个依赖包 |
| `ConfigAndFramingMath` | 4 | 干净环境下 `server/config.py` 加载全部默认值（上行 `16000` Hz、每帧 `960` 采样，下行 `24000` Hz、每帧 `1440` 采样，端口 `8080`，`gpt-4o`、`gpt-4o-mini-transcribe`、`gpt-4o-mini-tts`、`2025-04-01-preview`、`2024-12-01-preview`）；环境变量覆盖后会重新计算 `TTS_FRAME_SIZE`；`OpusEncoder.encode_all` 按 2,880 字节（24 kHz）切帧并在尾部补零、按 1,920 字节（16 kHz）切帧；`OpusDecoder.decode` 遇 `OpusError` 返回 `None` |
| `AudioAndLanguageHelpers` | 5 | `_pcm_to_wav` 为 16 kHz 和 24 kHz 16-bit 单声道 PCM 写入合法 RIFF/WAVE 头且载荷字节无损；`_normalize_whisper_language` 将 `zh-CN` 转为 `zh`、`en-US` 转为 `en`，去除空白并对空串返回 `None`；`recognize_speech` 对已有 `RIFF` WAV 直接透传，并在第 1 轮带语言提示返回空串时自动去掉 `language` 重试；`synthesize_speech` 以 30 秒超时发送 `voice="alloy"` 和 `response_format="pcm"`，异常时返回 `b""`；`generate_sine_pcm(440.0, 2.0)` 生成 64,000 字节且幅值在 `[-3000, 3000]` 内，`pcm_to_opus_frames` 切出 34 帧 |
| `EmotionAndLlmFallback` | 4 | `server/azure_llm.py` 的 `VALID_EMOTIONS` 共 8 项，与 `server/static/index.html` 中 `EMOTIONS` 的键集合一致；`chat()` 传入 `temperature=0.7`、`max_tokens=256`、`response_format={"type": "json_object"}` 并接受全部 8 种情绪；未知情绪、非法 JSON 和空响应均回落到 `neutral`；运行时异常返回中文兜底句与 `sad` |
| `XiaoZhiSessionStateMachine` | 4 | `hello` 握手返回 `transport="websocket"`、`session_id` 及 `audio_params`（`opus`、`24000` Hz、`1` 声道、`60` ms）；非 `LISTENING` 状态丢弃二进制帧，`abort` 复位为 `IDLE` 并清空缓冲；低于 1,920 字节的 PCM 跳过 STT 直接复位；完整一轮按 `stt` -> `llm` -> `tts:start` -> `tts:sentence_start` -> 二进制 Opus 帧 -> `tts:stop` 顺序发送并回到 `IDLE`，连续 12 轮后 `_history` 截断为 20 条 |
| `PackagingAndAssets` | 3 | `server/.env.example` 包含全部必需环境变量；`server/Dockerfile` 基于 `python:3.12-slim`、安装 `libopus0` 与 `libopus-dev`、暴露 `8080` 端口并启动 `uvicorn main:app`；`server/static/index.html` 请求 `/api/voice`、按 `16000` Hz 重采样并写入 44 字节 WAV 头、默认按 `24000` Hz 播放 PCM |
| `EvidenceNumberParity` | 3 | `README.md` 和 `README-CN.md` 均包含 5 个编号问题与 5 个编号结果；README 中引用的关键代码常量与 `server/` 源码一致；`README.md`、`README-CN.md`、`docs/TESTING.md` 和 `docs/TESTING_CN.md` 声明的测试数均为实际收集的 `27` |

## 离线测试未覆盖的范围

- **真实 Azure OpenAI 调用与 Entra ID 登录。** 离线测试用内存桩替代了 `AzureCliCredential`、`httpx.post` 和 `AzureOpenAI`。`az login` 令牌获取、Azure RBAC 权限、模型部署状态及端到端 STT/LLM/TTS 延迟均未在离线测试中执行，本仓库也没有保存实测延迟日志。
- **原生 `libopus` 编解码行为。** `OpusDecoder` 和 `OpusEncoder` 的切帧和异常分支通过桩对象验证，未调用本机 `libopus0` 动态库。
- **StackChan 真机与浏览器 HTTPS 录音。** 本仓库未留存 M5Stack CoreS3 / StackChan 真机连接日志、ESP32-S3 播放录屏或浏览器 Web Audio 实测记录。
- **尚未实现的路线图功能。** `mcp` 消息、鉴权、限流、摄像头情绪识别、说话人分离与舵机控制目前未在 `server/` 中实现，不在测试范围内。
