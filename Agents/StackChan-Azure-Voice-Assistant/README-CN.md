# StackChan Azure 语音助手：面向出厂固件的 Azure OpenAI XiaoZhi WebSocket 服务端

[![设备](https://img.shields.io/badge/%E8%AE%BE%E5%A4%87-StackChan%20%C2%B7%20ESP32--S3%20%E5%87%BA%E5%8E%82%E5%9B%BA%E4%BB%B6-0078D4)](#协议与架构)
[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-gpt--4o--mini--transcribe%20%C2%B7%20GPT--4.1--mini%20%C2%B7%20gpt--4o--mini--tts-0078D4)](#实现效果)
[![协议](https://img.shields.io/badge/%E5%8D%8F%E8%AE%AE-XiaoZhi%20WebSocket%20%C2%B7%20Opus%20%2B%20JSON-0078D4)](#结果-1出厂固件基于-16-khz-和-24-khz-opus-的-xiaozhi-websocket-会话)
[![状态](https://img.shields.io/badge/%E7%8A%B6%E6%80%81-%E4%BB%85%E9%99%90%E6%BC%94%E7%A4%BA%20%C2%B7%20%E6%88%AA%E8%87%B3%202026--06--15-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-27%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

想把 M5Stack [StackChan](https://docs.m5stack.com/en/StackChan/) 桌面机器人（基于 [CoreS3](https://docs.m5stack.com/en/core/CoreS3) 的 ESP32-S3）接入自建 AI 后端，通常需要修改并重新烧录固件。StackChan 出厂固件内置了 [XiaoZhi WebSocket 协议](https://github.com/78/xiaozhi-esp32/blob/main/docs/websocket.md) 客户端，因此 `server/` 用 Python FastAPI 实现了该协议的云端服务端，后端对接 Azure OpenAI（`gpt-4o-mini-transcribe`、`GPT-4.1-mini` / `gpt-4o`、`gpt-4o-mini-tts`），设备端无需改动固件。本仓库回答 5 个具体问题：

1. 面向出厂固件 StackChan，`server/xiaozhi_handler.py` 实现了哪些 XiaoZhi WebSocket 状态、JSON 帧和 Opus 音频参数？
2. `server/azure_speech.py` 和 `server/azure_llm.py` 用哪些 Azure OpenAI 端点、模型部署和认证路径完成 STT -> LLM -> TTS 对话？
3. `server/azure_llm.py` 如何把模型回复映射为 StackChan 表情，并在输出格式异常或报错时回退？
4. 没有 StackChan 真机时，`server/main.py` 暴露了哪些 HTTP 路由、上传限制和浏览器演示流程？
5. 在没有 Azure 凭据和硬件时能离线验证什么，当前演示版存在哪些安全边界和代码与旧指南的差异？

5 个问题的答案见[实现效果](#实现效果)。协议架构与设备端语音栈见[协议与架构](#协议与架构)，原完整说明保留在 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)，测试覆盖详情见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。要在本地运行离线测试或对接自己的 Azure OpenAI 资源，按[操作步骤](#操作步骤)执行。

开始之前要知道 4 点：

- **仅限演示，无内置鉴权与限流。** `server/main.py` 配置了 `allow_origins=["*"]`，对 `/api/health`、`/api/voice` 和 `/xiaozhi/v1/` 均不校验 API key、OAuth 令牌或 WebSocket `Authorization` 头。任何共享或公网部署前必须补充认证与限流。
- **日期与预览版 API。** 代码与文档状态截至 2026-06-15（首次 Git 提交日期；仓库文件未记录实测运行日期）。`server/config.py` 默认使用预览版 API：`AZURE_OPENAI_AUDIO_API_VERSION=2025-04-01-preview` 与 `AZURE_OPENAI_API_VERSION=2024-12-01-preview`。
- **未留存在线延迟与真机日志。** 本仓库不包含 Azure 端到端耗时、语音识别准确率或 StackChan 真机联调日志，仅包含服务端源码、冒烟客户端、浏览器演示页与 27 项离线测试。
- **默认 LLM 部署名与语音认证差异。** `server/config.py` 与 `server/.env.example` 中 `AZURE_OPENAI_DEPLOYMENT` 默认值为 `gpt-4o`，而 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 推荐配置为 `gpt-4-1-mini`；`server/azure_speech.py` 仅使用 `AzureCliCredential`（Entra ID 令牌）且将 TTS 音色固定为 `voice="alloy"`，不使用 `AZURE_OPENAI_KEY` 或 `AZURE_SPEECH_KEY`。

## 实现效果

按工作的先后顺序，5 个结果：

1. [出厂固件基于 16 kHz 和 24 kHz Opus 的 XiaoZhi WebSocket 会话](#结果-1出厂固件基于-16-khz-和-24-khz-opus-的-xiaozhi-websocket-会话)：`/xiaozhi/v1/` 的 4 状态机接收 16 kHz 单声道 60 ms 上行 Opus 帧（`960` 采样，丢弃低于 `1,920` 字节的轮次），以 `48` ms 节流回传 24 kHz 下行 Opus 帧（`1,440` 采样 / `2,880` 字节），单会话保留最多 `20` 条历史消息。
2. [基于 Entra ID 令牌的 3 个 Azure OpenAI 部署](#结果-2基于-entra-id-令牌的-3-个-azure-openai-部署)：同一个 `AZURE_OPENAI_ENDPOINT` 上运行 3 个部署（`gpt-4o-mini-transcribe`、`gpt-4-1-mini` 或默认 `gpt-4o`、`gpt-4o-mini-tts`），使用 `2025-04-01-preview` 和 `2024-12-01-preview` API、STT 2 轮语言回退、LLM `temperature=0.7` / `max_tokens=256` 及单次 `30` 秒超时。
3. [8 种 StackChan 表情与确定性异常回退](#结果-38-种-stackchan-表情与确定性异常回退)：`server/azure_llm.py` 定义的 `8` 种情绪与 `server/static/index.html` 的 `8` 个表情一一对应，未知情绪或非法 JSON 回落为 `neutral`，运行时异常回落为 `sad`。
4. [4 个 FastAPI 路由与 HTTPS 浏览器语音演示](#结果-44-个-fastapi-路由与-https-浏览器语音演示)：`server/main.py`（版本 `0.1.0`，端口 `8080`）暴露 `4` 个路由，设置 `10` MB 上传上限（HTTP `413`）、`0.45` 秒最短 WAV 校验与每阶段 `30` 秒超时，附带 `3003` 端口浏览器演示页和发送 `2.0` 秒 `440` Hz 正弦波（`64,000` 字节、`34` 帧 Opus）的 WebSocket 冒烟客户端。
5. [离线单元测试覆盖与代码差异盘点](#结果-5离线单元测试覆盖与代码差异盘点)：`27` 项标准库离线测试覆盖 `server/` 下全部 `7` 个 Python 文件；截至 `2026-06-15`，在线 Azure 延迟和真机实测结果未记录。

数据来源：下文全部数字与行为直接取自 [`server/`](server/) 下的 Python 源码（`config.py`、`main.py`、`xiaozhi_handler.py`、`azure_speech.py`、`azure_llm.py`、`opus_codec.py`、`test_client.py`）、[`server/static/index.html`](server/static/index.html)、[`server/.env.example`](server/.env.example)、[`server/Dockerfile`](server/Dockerfile)、[`server/requirements.txt`](server/requirements.txt)、原指南 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 以及离线测试 [`tests/test_offline.py`](tests/test_offline.py)（测试说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）。工作日期 `2026-06-15` 取自 `Agents/StackChan-Azure-Voice-Assistant` 的首次 Git 提交日期。

### 结果 1：出厂固件基于 16 kHz 和 24 kHz Opus 的 XiaoZhi WebSocket 会话

`server/xiaozhi_handler.py` 在 `/xiaozhi/v1/` 上实现了 4 状态机 `XiaoZhiSession`（`idle`、`listening`、`thinking`、`speaking`）。收到 `hello` 后，服务端声明下行使用 24 kHz 单声道 60 ms Opus，以直接匹配 Azure OpenAI TTS 返回的 PCM，无需在服务端重采样。非 `listening` 状态下收到的二进制 Opus 帧直接丢弃；`listen` 的 `start` 或 `detect` 会重建带状态的 `OpusDecoder`；`listen` `stop` 时若累积 PCM 少于 1,920 字节（16 kHz 16-bit 单声道下的 60 ms），直接复位且不调用 STT。下行 TTS 音频按 2,880 字节（24 kHz、60 ms、1,440 采样）切帧并在尾部补零，按 `60 ms * 0.8 = 48 ms` 节流发送。每个 WebSocket 会话最多保留 20 条历史消息（10 轮问答）。

| 方向 | 格式 | 已实现的帧与参数 |
|---|---|---|
| 设备 -> 服务端 | Binary | 按 16 kHz、1 声道、60 ms 解码的 Opus 帧（`960` 采样、`1,920` 字节 PCM）；低于 `1,920` 字节直接复位 |
| 设备 -> 服务端 | JSON | `hello`、`listen`（`start`、`detect`、`stop`）、`abort`（`mcp` 见 XiaoZhi 协议与规划，`xiaozhi_handler.py` 暂未处理） |
| 服务端 -> 设备 | Binary | 按 24 kHz、1 声道、60 ms 编码的 Opus 帧（`1,440` 采样、`2,880` 字节 PCM），尾帧补零，每 `48` ms 发送一帧 |
| 服务端 -> 设备 | JSON | `hello`（含 `session_id` 与 `audio_params`）、`stt`（`text`）、`llm`（`emotion`）、`tts`（`start`、`sentence_start`、`stop`） |

`server/xiaozhi_handler.py` 中 `_handle_hello` 返回的握手消息：

```json
{
  "type": "hello",
  "transport": "websocket",
  "session_id": "<uuid>",
  "audio_params": {
    "format": "opus",
    "sample_rate": 24000,
    "channels": 1,
    "frame_duration": 60
  }
}
```

边界说明：`server/config.py` 中 `TTS_FRAME_SIZE = 24000 * 60 // 1000` 实际算得 `1440`，但同行注释仍写着 `# 960 samples`。[`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 表格里提到的 `mcp` 与 `alert` 尚未在 `server/xiaozhi_handler.py` 中实现。

### 结果 2：基于 Entra ID 令牌的 3 个 Azure OpenAI 部署

全部 3 个 AI 环节共用同一个 `AZURE_OPENAI_ENDPOINT`，使用 `AzureCliCredential` 申请面向 `https://cognitiveservices.azure.com/.default` 的 Microsoft Entra ID 令牌。`server/azure_speech.py` 通过 `httpx` 直接调用 Azure OpenAI 音频 REST 接口，单次超时 30 秒：`recognize_speech` 将原始 PCM 封装为 16 kHz 16-bit 单声道 WAV（若输入已带 `RIFF` 头则直接透传），第 1 轮附带归一化短语言码（如 `zh-CN` -> `zh`），返回空串时第 2 轮自动去掉语言参数重试。`synthesize_speech` 以 `voice="alloy"` 请求 24 kHz 单声道原始 PCM，出错时返回 `b""`。`server/azure_llm.py` 调用 `AzureOpenAI.chat.completions.create`，参数固定为 `temperature=0.7`、`max_tokens=256`、`response_format={"type": "json_object"}`。

| 部署环境变量 | 指南配置 / 代码默认值 | API 路径与用途 |
|---|---|---|
| `AZURE_OPENAI_STT_DEPLOYMENT` | `gpt-4o-mini-transcribe`（指南标注 `2025-03-20`） | `POST /openai/deployments/{deployment}/audio/transcriptions?api-version=2025-04-01-preview`（语音识别，2 轮语言回退，`30` 秒超时） |
| `AZURE_OPENAI_DEPLOYMENT` | 指南：`gpt-4-1-mini`（`gpt-4.1-mini`）；代码默认：`gpt-4o` | Azure OpenAI Chat Completions（`api-version=2024-12-01-preview`，JSON 模式，`temperature=0.7`，`max_tokens=256`） |
| `AZURE_OPENAI_TTS_DEPLOYMENT` | `gpt-4o-mini-tts` | `POST /openai/deployments/{deployment}/audio/speech?api-version=2025-04-01-preview`（`voice="alloy"`，`response_format="pcm"`，24 kHz 单声道，`30` 秒超时） |

边界说明：`server/azure_llm.py` 在设置 `AZURE_OPENAI_KEY` 时可切换为密钥认证（文件顶部注释写着 `DefaultAzureCredential`，代码实际实例化的是 `AzureCliCredential`）；`server/azure_speech.py` 仅支持 `AzureCliCredential`，不会读取 `AZURE_OPENAI_KEY`、`AZURE_SPEECH_KEY` 或 `AZURE_SPEECH_VOICE`。

### 结果 3：8 种 StackChan 表情与确定性异常回退

`server/azure_llm.py` 在系统提示词中要求模型以 JSON 返回 `{"text": "...", "emotion": "..."}`，并按 `VALID_EMOTIONS` 校验 `emotion`（共 `8` 种：`happy`、`sad`、`surprised`、`angry`、`neutral`、`laughing`、`shy`、`confused`），与 `server/static/index.html` 的 `8` 个表情映射完全一致。在发送 TTS 音频前，`server/xiaozhi_handler.py` 先推送情绪消息，让 StackChan 切换屏幕表情：

```json
{"type": "llm", "emotion": "happy", "text": ""}
```

`server/azure_llm.py` 与 `tests/test_offline.py` 验证的回退规则：

- 未知情绪值 -> 保留回复文本，情绪回落为 `neutral`。
- 非法 JSON（`JSONDecodeError` 或 `KeyError`） -> 返回模型原始文本（为空时返回 `"嗯，我没听清楚呢"`），情绪回落为 `neutral`。
- 运行时或网络异常 -> 记录 `LLM error:` 日志，返回 `"抱歉，我现在有点累了，稍后再聊吧"` 与 `sad`。

### 结果 4：4 个 FastAPI 路由与 HTTPS 浏览器语音演示

`server/main.py`（`FastAPI(title="Azure XiaoZhi Server", version="0.1.0")`，默认监听 `0.0.0.0:8080`）提供 4 个路由，支持 StackChan 真机、浏览器演示和 Python 冒烟客户端：

| 端点 | 方法 / 协议 | 用途与代码约束 |
|---|---|---|
| `/api/health` | `GET` | 返回 `{"status": "ok", "version": "0.1.0", "speech_region": "<AZURE_SPEECH_REGION>"}`（默认 `eastasia`） |
| `/xiaozhi/v1/` | `WebSocket` | 有状态的 XiaoZhi 设备会话（`hello`、`listen`、`abort`、二进制 Opus、20 条历史上限） |
| `/` | `GET` | 返回 `server/static/index.html`；文件缺失时返回 HTTP `404` 错误页 |
| `/api/voice` | `POST`（multipart） | 无状态浏览器单轮接口（`history=[]`）：上传上限 `10` MB（HTTP `413`），时长 `< 0.45` 秒返回 `audio_too_short`，每阶段超时 `30` 秒（`stt_timeout`、`stt_empty`、`llm_timeout`），返回含 base64 24 kHz PCM 的 JSON |

没有硬件时，`server/static/index.html` 在浏览器录制 `audio/webm;codecs=opus`，用 `OfflineAudioContext` 重采样为 16 kHz 单声道 16-bit WAV（44 字节头），提交给 `/api/voice`，再用 `AudioContext` 播放 24 kHz PCM。非 `localhost` 访问麦克风需要 HTTPS（指南使用自签证书在 `3003` 端口启动 `uvicorn`）。另外，`server/test_client.py` 可直连 `/xiaozhi/v1/`，发送 2.0 秒 440 Hz 正弦波（64,000 字节 PCM 切成 34 帧 60 ms Opus）并等待最多 30 秒响应。

### 结果 5：离线单元测试覆盖与代码差异盘点

执行 `python -m unittest discover -s tests -v` 会运行 7 个测试类共 27 项标准库离线测试（`ServerSyntaxAndStructure`、`ConfigAndFramingMath`、`AudioAndLanguageHelpers`、`EmotionAndLlmFallback`、`XiaoZhiSessionStateMachine`、`PackagingAndAssets`、`EvidenceNumberParity`），不依赖 Azure、网络或本机 `libopus`。详细说明与未测范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

截至 2026-06-15 盘点到的代码与旧指南差异（为不改动现有 `server/` 代码而保持原状）：

- `server/requirements.txt` 列出 8 个包，包含代码中未导入的 `azure-cognitiveservices-speech>=1.42`，而 `server/azure_speech.py` 导入的 `httpx` 未直接列出，仅依赖 `openai>=1.60` 传递安装。
- `server/config.py` 将 `AZURE_OPENAI_DEPLOYMENT` 默认为 `gpt-4o`，而 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 配置为 `gpt-4-1-mini`。
- `server/static/index.html` 在聊天记录里用 `innerHTML` 渲染回复文本，且前后端均无鉴权。
- 本仓库未留存 Azure 实测延迟、语音识别准确率或 StackChan 真机联调日志。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步）：`python -m unittest discover -s tests`，共 27 项 | 本机；实测环境为 Windows 和 Python 3.13.17 | 不到 1 秒：`unittest` 报告 0.15 到 0.18 秒，算上解释器启动为 0.44 到 0.49 秒；2026 年 12 月 8 日运行 3 次 | 不产生 Azure 费用 |
| 安装 `libopus` 与 Python 依赖（第 2 步） | Linux、WSL 或容器 | 未记录 | 不产生 Azure 费用 |
| 创建 `.env`、登录并在 `8080` 端口启动 FastAPI（第 3、4 步） | 本机 | 未记录 | 不产生 Azure 费用：启动服务端和调用 `GET /api/health` 都不会调用 Azure OpenAI 部署 |
| StackChan 或 WebSocket 冒烟客户端发起一轮语音对话（第 5 步） | StackChan App 或本机，连接你的 Azure OpenAI 资源 | 未记录；仓库没有保存在线延迟日志 | 由你的 Azure OpenAI 部署计费：每轮先调用 STT 部署，识别文本不为空时再调用对话和 TTS 部署；本仓库没有记录这些部署的价格 |
| `3003` 端口的 HTTPS 浏览器语音演示（第 6 步） | 本机与浏览器，连接你的 Azure OpenAI 资源 | 未记录 | 由你的 Azure OpenAI 部署计费，与第 5 步相同；价格未记录 |
| 构建并运行 Docker 镜像（第 7 步，可选） | Docker 主机 | 未记录 | 构建不产生 Azure 费用；语音对话的费用与第 5 步相同 |

数据来源：离线测试的耗时是 2026 年 12 月 8 日实测的，在 Windows 和 Python 3.13.17 上运行了 3 次 `python -m unittest discover -s tests`；测试代码在 [`tests/test_offline.py`](tests/test_offline.py)。其他阶段没有耗时记录：本仓库没有保存 Azure 在线延迟、服务端启动或 StackChan 真机运行日志（见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md#离线测试未覆盖的范围)）。表中没有按目录价算出的金额：仓库没有为服务端指定 Azure 虚拟机规格，所以 2026 年 12 月 8 日从 Azure Retail Prices API 读取的 Linux 按需目录价用不上；仓库也没有记录 Azure OpenAI 部署的价格。表中数字不包括存储、网络和空闲时间，也不包括语音对话产生的 Azure OpenAI 费用。

## 协议与架构

本节概括设备端语音栈与云端链路；完整背景说明、ASCII 流程图与后续规划清单保留在 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)。

### 设备端语音栈

StackChan 基于 M5Stack [CoreS3](https://docs.m5stack.com/en/core/CoreS3)（ESP32-S3，240 MHz 双核，16 MB Flash，8 MB PSRAM，双 ES7210 麦克风，1 W 扬声器，2.0 寸触控屏，GC0308 0.3 MP 摄像头，9 轴 IMU，双舵机）。出厂固件采用 AI Agent 模式和 XiaoZhi 兼容设备协议：

| 层级 | 设备实际使用 | 来源 |
|---|---|---|
| 语音入口 | 唤醒词或触摸启动 AI Agent 对话，默认唤醒词为 `Hi, StackChan` | [M5Stack StackChan 文档](https://docs.m5stack.com/en/StackChan/) |
| 麦克风硬件 | 双麦克风，经 ES7210 音频编解码芯片采集 | [M5Stack StackChan 文档](https://docs.m5stack.com/en/StackChan/) |
| 上行音频 | Opus 二进制帧，单声道，16 kHz，每帧 60 ms（`960` 采样） | [xiaozhi-esp32 WebSocket 协议](https://github.com/78/xiaozhi-esp32/blob/main/docs/websocket.md) |
| 控制通道 | WebSocket JSON 消息：`hello`、`listen`、`stt`、`llm`、`tts`、`mcp` | [xiaozhi-esp32 WebSocket 协议](https://github.com/78/xiaozhi-esp32/blob/main/docs/websocket.md) |
| 下行音频 | 服务端回传 Opus 二进制帧；`server/xiaozhi_handler.py` 声明 24 kHz 下行以匹配 Azure OpenAI TTS PCM | [xiaozhi-esp32 WebSocket 协议](https://github.com/78/xiaozhi-esp32/blob/main/docs/websocket.md) |
| App 配置 | StackChan World App 配置 AI Agent 的服务端地址、对话语言、模型、音色、语速、音调与识别速度 | [M5Stack StackChan 文档](https://docs.m5stack.com/en/StackChan/) |

### 架构与协议时序

```mermaid
flowchart LR
    subgraph Device["StackChan (ESP32-S3 Stock Firmware)"]
        MIC["Dual Mic ES7210"]
        WS["XiaoZhi WebSocket Client"]
        SPK["Speaker and Touch LCD"]
    end

    subgraph Azure["Azure Cloud Backend (server/)"]
        GW["FastAPI Gateway /xiaozhi/v1/"]
        STT["gpt-4o-mini-transcribe (STT)"]
        LLM["GPT-4.1-mini (Chat + Emotion)"]
        TTS["gpt-4o-mini-tts (TTS)"]
    end

    MIC -->|"16 kHz Opus"| WS
    WS <-->|"ws/wss Opus + JSON"| GW
    GW -->|"16 kHz WAV"| STT
    STT -->|"text"| LLM
    LLM -->|"reply + emotion"| TTS
    TTS -->|"24 kHz PCM"| GW
    GW -->|"24 kHz Opus + JSON"| WS
    WS --> SPK
```

单轮 WebSocket 交互中，设备先发 `hello`，收到带 `session_id` 和 24 kHz `audio_params` 的 `hello` 响应；随后在 `listen start` 与 `listen stop` 之间发送 60 ms Opus 帧；服务端依次返回 `stt` 文本、`llm` 情绪、`tts start` / `sentence_start`、24 kHz Opus 音频帧与 `tts stop`。参考资料：[StackChan GitHub](https://github.com/m5stack/StackChan)、[xiaozhi-esp32](https://github.com/78/xiaozhi-esp32)、[Azure OpenAI Whisper](https://learn.microsoft.com/azure/ai-services/openai/whisper-quickstart)、[Azure OpenAI Text-to-Speech](https://learn.microsoft.com/azure/ai-services/openai/text-to-speech-quickstart)。

### 仅限演示的安全边界

本仓库仅作演示后端。`server/main.py` 开启了宽松 CORS（`allow_origins=["*"]`），不校验 WebSocket `Authorization` 请求头，对 `/api/voice` 和 `/api/health` 均无身份验证，也未实现客户端限流。在离开受控测试网络之前，必须在外层补充 TLS 反向代理、令牌认证和限流。

## 操作步骤

以下步骤先在本地跑通离线测试，再按需启动服务端连接你自己的 Azure OpenAI 部署。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取代码并运行 27 项离线测试（不需要 Azure 或 `libopus`） | `git sparse-checkout`、`python -m unittest discover -s tests` | < 1 秒 |
| 2 | Linux / WSL / 容器 | 安装 `libopus` 与 Python 依赖 | `sudo apt-get install -y libopus0 libopus-dev`、`pip install -r requirements.txt` | 未记录 |
| 3 | 本机 | 创建 `.env` 并填入 Azure OpenAI 端点与部署名 | `cp .env.example .env` | 未记录 |
| 4 | 本机 | 用 Entra ID 登录并在 `8080` 端口启动 FastAPI | `az login --use-device-code`、`python main.py` | 未记录 |
| 5 | StackChan App 或本机 | 将设备指向 `/xiaozhi/v1/` 或运行 WebSocket 冒烟客户端 | `python test_client.py --url ws://localhost:8080/xiaozhi/v1/` | 未记录 |
| 6 | 本机与浏览器 | 在 `3003` 端口启动 HTTPS 浏览器演示 | `openssl req ...`、`uvicorn main:app --host 0.0.0.0 --port 3003 --ssl-keyfile key.pem --ssl-certfile cert.pem` | 未记录 |
| 7（可选） | Docker 主机 | 构建并运行 `server/Dockerfile`（`python:3.12-slim` + `libopus`） | `docker build -t stackchan-server .`、`docker run ...` | 未记录 |

前提条件：

- **仅运行离线测试。** 只需要 Python 3.12+ 标准库，不需要 Azure 账号、`libopus` 或第三方 pip 包。
- **运行在线服务端。** 需要 Python 3.12+、系统库 `libopus0` 与 `libopus-dev`，以及 `server/requirements.txt` 中的依赖包（`fastapi>=0.115`、`uvicorn[standard]>=0.34`、`websockets>=14.0`、`openai>=1.60`、`opuslib>=3.0`、`python-dotenv>=1.0`、`azure-identity>=1.19`）。
- **Azure 资源与权限。** 1 个 Azure OpenAI 资源并已创建 3 个部署（`gpt-4o-mini-transcribe`、`gpt-4-1-mini` 或 `gpt-4o`、`gpt-4o-mini-tts`），本地通过 Azure CLI（`az login`）登录且账号具备 Cognitive Services OpenAI User 权限以获取 Entra ID 令牌。
- **客户端。** M5Stack StackChan 与 StackChan World App、支持 HTTPS 的桌面浏览器（`3003` 端口），或 `server/test_client.py`。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/StackChan-Azure-Voice-Assistant
cd Agents/StackChan-Azure-Voice-Assistant

python -m unittest discover -s tests
```

预期输出（不需要 Azure 访问权限或第三方依赖）：

```text
...........................
----------------------------------------------------------------------
Ran 27 tests in <n>s

OK
```

### 2. 安装 libopus 与 Python 依赖

```bash
cd server

sudo apt-get install -y libopus0 libopus-dev

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. 配置环境变量

把 `server/.env.example` 复制为 `server/.env`，填入你的 Azure OpenAI 端点与部署名：

```bash
cp .env.example .env
```

```env
AZURE_OPENAI_ENDPOINT=https://<your-azure-ai-resource>.cognitiveservices.azure.com/
AZURE_OPENAI_DEPLOYMENT=gpt-4-1-mini
AZURE_OPENAI_STT_DEPLOYMENT=gpt-4o-mini-transcribe
AZURE_OPENAI_TTS_DEPLOYMENT=gpt-4o-mini-tts
AZURE_OPENAI_AUDIO_API_VERSION=2025-04-01-preview
SERVER_PORT=8080
```

保持 `AZURE_OPENAI_KEY` 为空即可在全部 3 个环节统一使用 Entra ID 令牌。如果不设置 `AZURE_OPENAI_DEPLOYMENT`，`server/config.py` 会默认回落到 `gpt-4o`。

### 4. 登录 Azure 并启动服务端

```bash
az login --use-device-code
python main.py
```

访问 `http://0.0.0.0:8080` 的 `GET /api/health` 确认服务已启动，`server/main.py` 预期返回：

```json
{"status": "ok", "version": "0.1.0", "speech_region": "eastasia"}
```

### 5. 连接 StackChan 或运行 WebSocket 冒烟客户端

连接 StackChan 真机时，在 StackChan World 手机 App 中依次操作：

1. 进入 **Settings -> AI Agent Config**。
2. 把 Server URL 改为 `ws://YOUR_SERVER:8080/xiaozhi/v1/`。
3. 重启 StackChan，设备即按出厂固件自动连入。

没有硬件时，在 `server/` 目录运行 `server/test_client.py` 验证 WebSocket 握手：

```bash
python test_client.py --url ws://localhost:8080/xiaozhi/v1/
```

`server/test_client.py` 的预期开头输出：

```text
← hello reply: {"type": "hello", "transport": "websocket", "session_id": "<uuid>", "audio_params": {"format": "opus", "sample_rate": 24000, "channels": 1, "frame_duration": 60}}
Sending 2 s test tone...
listen-stop sent, waiting for server responses...
```

### 6. 启动 HTTPS 浏览器演示（不需要设备）

非 `localhost` 环境下，浏览器要求 HTTPS 才允许调用麦克风：

```bash
openssl req -x509 -newkey rsa:2048 -keyout key.pem -out cert.pem -days 365 -nodes -subj "/CN=your-server"
uvicorn main:app --host 0.0.0.0 --port 3003 --ssl-keyfile key.pem --ssl-certfile cert.pem
```

在浏览器打开 `https://YOUR_SERVER:3003/`，按住录音按钮说话不少于 0.45 秒后松开，页面会显示 STT 识别文本、回复、表情并播放 24 kHz TTS 语音。

### 7. 可选：使用 Docker 构建并运行

`server/Dockerfile` 基于 `python:3.12-slim` 安装 `libopus0` 与 `libopus-dev`，在 `8080` 端口运行 `uvicorn`：

```bash
docker build -t stackchan-server .
docker run --rm -p 8080:8080 --env-file .env stackchan-server
```

由于 `server/azure_speech.py` 使用 `AzureCliCredential`，在容器内发起真实语音请求前需挂载本机 Azure CLI 会话目录或在容器内完成 Entra 认证。

### 某一步停下来时

| 看到的现象 | 处理方法 |
|---|---|
| `/api/voice` 返回 HTTP `413` `{"error": "file too large"}` | 浏览器录音 WAV 不能超过 `10` MB（`server/main.py` 中的 `MAX_UPLOAD_BYTES`） |
| `/api/voice` 返回 `"reason": "audio_too_short"` | 按住录音按钮至少 `0.45` 秒，确保 WAV 含有效人声 |
| 返回 `"reason": "stt_timeout"` 或 `"reason": "stt_empty"` | 检查 `az login`、`AZURE_OPENAI_ENDPOINT` 和 `AZURE_OPENAI_STT_DEPLOYMENT`，并靠近麦克风重试（单阶段超时 `30` 秒） |
| 返回 `"reason": "llm_timeout"` | 检查 `AZURE_OPENAI_DEPLOYMENT` 配额与到 `AZURE_OPENAI_ENDPOINT` 的网络连通性（单阶段超时 `30` 秒） |
| 访问 `/` 返回 HTTP `404`（`server/main.py` 捕获 `FileNotFoundError`） | 确认 `server/static/index.html` 位于 `server/main.py` 同级 `static/` 目录 |
| `opuslib` 加载 `libopus` 失败，或出现 `Opus decode error:` / `Opus encode error` | 在 Linux 安装 `libopus0` 和 `libopus-dev`，并确认输入为 16 kHz / 24 kHz 单声道 60 ms Opus 帧 |
| 日志出现 `STT error:`、`TTS error:` 或 `LLM error:`（回复回落为 `"抱歉，我现在有点累了，稍后再聊吧"` / `sad`） | 运行 `az login --use-device-code`，核对 `AZURE_OPENAI_ENDPOINT`、3 个部署名及 RBAC 权限 |
| 服务端日志出现 `bad JSON:` | 确认 WebSocket 客户端发送的控制消息（`hello`、`listen`、`abort`）为合法 UTF-8 JSON |
| `test_client.py` 输出 `Timeout waiting for server.` | 确认 `main.py` 已启动且 Azure 认证正常；440 Hz 纯正弦波可能被 STT 识别为空，导致 `xiaozhi_handler.py` 复位而不发送 TTS |
| 浏览器提示 `麦克风权限被拒绝` | 用自签证书在 `3003` 端口以 HTTPS 启动 `uvicorn`（或改用 `localhost`），并在浏览器授予麦克风权限 |
