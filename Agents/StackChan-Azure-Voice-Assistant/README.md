# StackChan Azure Voice Assistant: Stock-Firmware XiaoZhi WebSocket Server on Azure OpenAI

[![Device](https://img.shields.io/badge/device-StackChan%20%C2%B7%20ESP32--S3%20stock%20firmware-0078D4)](#protocol-and-architecture)
[![Models](https://img.shields.io/badge/models-gpt--4o--mini--transcribe%20%C2%B7%20GPT--4.1--mini%20%C2%B7%20gpt--4o--mini--tts-0078D4)](#results)
[![Protocol](https://img.shields.io/badge/protocol-XiaoZhi%20WebSocket%20%C2%B7%20Opus%20%2B%20JSON-0078D4)](#result-1-stock-firmware-xiaozhi-websocket-session-on-16-khz-and-24-khz-opus)
[![Status](https://img.shields.io/badge/status-demo%20only%20%C2%B7%20as%20of%202026--06--15-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-27%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Connecting an M5Stack [StackChan](https://docs.m5stack.com/en/StackChan/) desktop robot (ESP32-S3 on [CoreS3](https://docs.m5stack.com/en/core/CoreS3)) to a custom AI backend normally requires editing and reflashing firmware. Because StackChan ships with a [XiaoZhi WebSocket protocol](https://github.com/78/xiaozhi-esp32/blob/main/docs/websocket.md) client in factory firmware, `server/` implements the cloud server side in Python FastAPI against Azure OpenAI (`gpt-4o-mini-transcribe`, `GPT-4.1-mini` / `gpt-4o`, and `gpt-4o-mini-tts`) so the device connects with zero firmware edits. This repository answers 5 concrete questions about that backend:

1. Which XiaoZhi WebSocket states, JSON frames, and Opus audio parameters does `server/xiaozhi_handler.py` implement for stock-firmware StackChan?
2. Which Azure OpenAI endpoints, model deployments, and authentication paths run the STT -> LLM -> TTS turn in `server/azure_speech.py` and `server/azure_llm.py`?
3. How does `server/azure_llm.py` map replies to StackChan facial expressions and fall back when model output is malformed or errors out?
4. What HTTP routes, upload limits, and browser demo workflow does `server/main.py` expose for testing without physical StackChan hardware?
5. What is verified offline without Azure credentials or hardware, and what demo-only boundaries and code-vs-guide gaps exist?

The answers are under [Results](#results). Protocol diagrams and the device-side voice stack are under [Protocol and Architecture](#protocol-and-architecture), with the original full guide preserved in [`docs/GUIDE.md`](docs/GUIDE.md) and test coverage details in [`docs/TESTING.md`](docs/TESTING.md). To run the offline tests or deploy the server against your own Azure OpenAI resource, follow the [Steps](#steps).

4 things to know before you start:

- **Demo only, no auth or rate limiting.** `server/main.py` sets `allow_origins=["*"]` on CORS and accepts requests on `/api/health`, `/api/voice`, and `/xiaozhi/v1/` without validating API keys, OAuth tokens, or the WebSocket `Authorization` header. Add authentication and rate limiting before any shared or public deployment.
- **Date and preview API versions.** The code and guide reflect the state as of 2026-06-15 (first commit date; no live test run date is recorded in the files). `server/config.py` defaults to `AZURE_OPENAI_AUDIO_API_VERSION=2025-04-01-preview` and `AZURE_OPENAI_API_VERSION=2024-12-01-preview`.
- **No live latency or hardware logs stored.** No live Azure round-trip latency, STT accuracy metric, or physical StackChan capture log is recorded in this repository; only the server implementation, smoke client, browser demo, and 27 offline tests are present.
- **Default LLM deployment and speech auth nuances.** `server/config.py` and `server/.env.example` default `AZURE_OPENAI_DEPLOYMENT` to `gpt-4o`, while [`docs/GUIDE.md`](docs/GUIDE.md) configures `gpt-4-1-mini`; `server/azure_speech.py` uses `AzureCliCredential` (Entra ID bearer tokens) only and hardcodes TTS `voice="alloy"`, ignoring `AZURE_OPENAI_KEY` and `AZURE_SPEECH_KEY`.

## Results

5 results, in the order of the work:

1. [Stock-firmware XiaoZhi WebSocket session on 16 kHz and 24 kHz Opus](#result-1-stock-firmware-xiaozhi-websocket-session-on-16-khz-and-24-khz-opus): 4 states on `/xiaozhi/v1/` process 16 kHz mono 60 ms uplink Opus frames (`960` samples, dropping turns under `1,920` bytes), pace 24 kHz downlink Opus frames (`1,440` samples / `2,880` bytes) every `48` ms, and retain up to `20` history messages per session.
2. [Three Azure OpenAI deployments over Entra ID bearer tokens](#result-2-three-azure-openai-deployments-over-entra-id-bearer-tokens): 3 deployments (`gpt-4o-mini-transcribe`, `gpt-4-1-mini` or default `gpt-4o`, `gpt-4o-mini-tts`) on one `AZURE_OPENAI_ENDPOINT` use API versions `2025-04-01-preview` and `2024-12-01-preview`, 2-pass STT language fallback, LLM `temperature=0.7` and `max_tokens=256`, and `30` s per-request timeouts.
3. [Eight StackChan emotions with deterministic fallback](#result-3-eight-stackchan-emotions-with-deterministic-fallback): `8` emotion labels in `server/azure_llm.py` match the `8` entries in `server/static/index.html`, with unknown emotions and bad JSON falling back to `neutral` and exceptions falling back to `sad`.
4. [Four FastAPI routes and an HTTPS browser voice demo](#result-4-four-fastapi-routes-and-an-https-browser-voice-demo): `server/main.py` (`0.1.0`, port `8080`) exposes `4` routes with a `10` MB upload limit (HTTP `413`), a `0.45` s minimum WAV guard, `30` s per-stage timeouts, and a browser demo on port `3003` plus a `2.0` s `440` Hz (`64,000` bytes, `34` Opus frames) WebSocket smoke client.
5. [Offline unittest coverage and documented code-vs-guide gaps](#result-5-offline-unittest-coverage-and-documented-code-vs-guide-gaps): `27` standard-library tests validate all `7` Python files under `server/`, while live Azure latency and physical hardware tests remain unrecorded as of `2026-06-15`.

Where they come from: every number and behavior below comes directly from the Python source files under [`server/`](server/) (`config.py`, `main.py`, `xiaozhi_handler.py`, `azure_speech.py`, `azure_llm.py`, `opus_codec.py`, `test_client.py`), [`server/static/index.html`](server/static/index.html), [`server/.env.example`](server/.env.example), [`server/Dockerfile`](server/Dockerfile), [`server/requirements.txt`](server/requirements.txt), the preserved guide [`docs/GUIDE.md`](docs/GUIDE.md), and the offline test suite [`tests/test_offline.py`](tests/test_offline.py) (documented in [`docs/TESTING.md`](docs/TESTING.md)). The work date `2026-06-15` is the first Git commit date of `Agents/StackChan-Azure-Voice-Assistant`.

### Result 1: Stock-firmware XiaoZhi WebSocket session on 16 kHz and 24 kHz Opus

`server/xiaozhi_handler.py` implements `XiaoZhiSession` with 4 states (`idle`, `listening`, `thinking`, `speaking`) on `/xiaozhi/v1/`. On `hello`, the server advertises 24 kHz mono 60 ms Opus downlink so Azure OpenAI TTS PCM does not need server-side resampling. Binary Opus frames received outside `listening` are discarded; `listen` `start` or `detect` resets the stateful `OpusDecoder`; `listen` `stop` drops turns shorter than 1,920 bytes (60 ms at 16 kHz 16-bit mono) without calling STT. Downlink TTS frames are zero-padded to 2,880 bytes (1,440 samples at 24 kHz, 60 ms) and paced at `60 ms * 0.8 = 48 ms`. Each WebSocket session caps conversation history at 20 messages (10 user/assistant turns).

| Direction | Format | Implemented frames and parameters |
|---|---|---|
| Device -> Server | Binary | Opus frames decoded at 16 kHz, 1 channel, 60 ms (`960` samples, `1,920` bytes PCM); turns `< 1,920` bytes reset |
| Device -> Server | JSON | `hello`, `listen` (`start`, `detect`, `stop`), `abort` (`mcp` is in the XiaoZhi spec and roadmap, not handled in `xiaozhi_handler.py`) |
| Server -> Device | Binary | Opus frames encoded at 24 kHz, 1 channel, 60 ms (`1,440` samples, `2,880` bytes PCM), zero-padded tail, paced every `48` ms |
| Server -> Device | JSON | `hello` (`session_id` + `audio_params`), `stt` (`text`), `llm` (`emotion`), `tts` (`start`, `sentence_start`, `stop`) |

Handshake reply produced by `_handle_hello` in `server/xiaozhi_handler.py`:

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

Limits: `server/config.py` computes `TTS_FRAME_SIZE = 24000 * 60 // 1000 = 1440` correctly, though its inline comment still says `# 960 samples`. `mcp` and `alert` messages listed in [`docs/GUIDE.md`](docs/GUIDE.md) are not yet implemented in `server/xiaozhi_handler.py`.

### Result 2: Three Azure OpenAI deployments over Entra ID bearer tokens

All 3 AI stages call a single `AZURE_OPENAI_ENDPOINT` using Microsoft Entra ID tokens from `AzureCliCredential` scoped to `https://cognitiveservices.azure.com/.default`. `server/azure_speech.py` calls Azure OpenAI audio REST endpoints directly through `httpx` with a 30 s timeout: `recognize_speech` wraps raw PCM into a 16 kHz 16-bit mono WAV container (passing through inputs that already start with `RIFF`), runs pass 1 with the normalized short language code (`zh-CN` -> `zh`), and falls back to pass 2 with auto-detection if pass 1 returns empty. `synthesize_speech` requests raw 24 kHz mono PCM with `voice="alloy"` and returns `b""` on failure. `server/azure_llm.py` calls `AzureOpenAI.chat.completions.create` with `temperature=0.7`, `max_tokens=256`, and `response_format={"type": "json_object"}`.

| Deployment env var | Guide / code default | API path and purpose |
|---|---|---|
| `AZURE_OPENAI_STT_DEPLOYMENT` | `gpt-4o-mini-transcribe` (guide notes `2025-03-20`) | `POST /openai/deployments/{deployment}/audio/transcriptions?api-version=2025-04-01-preview` (STT, 2-pass language fallback, `30` s timeout) |
| `AZURE_OPENAI_DEPLOYMENT` | guide: `gpt-4-1-mini` (`gpt-4.1-mini`); code default: `gpt-4o` | Azure OpenAI Chat Completions (`api-version=2024-12-01-preview`, JSON mode, `temperature=0.7`, `max_tokens=256`) |
| `AZURE_OPENAI_TTS_DEPLOYMENT` | `gpt-4o-mini-tts` | `POST /openai/deployments/{deployment}/audio/speech?api-version=2025-04-01-preview` (`voice="alloy"`, `response_format="pcm"`, 24 kHz mono, `30` s timeout) |

Limits: `server/azure_llm.py` supports optional `AZURE_OPENAI_KEY` fallback (its docstring names `DefaultAzureCredential`, while the code instantiates `AzureCliCredential`), whereas `server/azure_speech.py` uses `AzureCliCredential` only and ignores `AZURE_OPENAI_KEY`, `AZURE_SPEECH_KEY`, and `AZURE_SPEECH_VOICE`.

### Result 3: Eight StackChan emotions with deterministic fallback

`server/azure_llm.py` prompts the model to return `{"text": "...", "emotion": "..."}` in JSON mode and validates `emotion` against `VALID_EMOTIONS` (`8` labels: `happy`, `sad`, `surprised`, `angry`, `neutral`, `laughing`, `shy`, `confused`), matching the `8` emoji mappings in `server/static/index.html`. Before streaming TTS frames, `server/xiaozhi_handler.py` sends the emotion frame so StackChan updates its LCD face:

```json
{"type": "llm", "emotion": "happy", "text": ""}
```

Fallback rules verified in `server/azure_llm.py` and `tests/test_offline.py`:

- Unknown emotion label -> keeps `text`, replaces `emotion` with `neutral`.
- Invalid JSON (`JSONDecodeError` or `KeyError`) -> returns raw model text (or `"嗯，我没听清楚呢"` when empty) with `neutral`.
- Runtime or network exception -> logs `LLM error:` and returns `"抱歉，我现在有点累了，稍后再聊吧"` with `sad`.

### Result 4: Four FastAPI routes and an HTTPS browser voice demo

`server/main.py` (`FastAPI(title="Azure XiaoZhi Server", version="0.1.0")`, default `0.0.0.0:8080`) exposes 4 routes so the backend can be tested from a StackChan robot, a browser, or the Python smoke client:

| Endpoint | Method / protocol | Purpose and code guardrails |
|---|---|---|
| `/api/health` | `GET` | Returns `{"status": "ok", "version": "0.1.0", "speech_region": "<AZURE_SPEECH_REGION>"}` (default `eastasia`) |
| `/xiaozhi/v1/` | `WebSocket` | Stateful XiaoZhi device session (`hello`, `listen`, `abort`, binary Opus, 20-message history) |
| `/` | `GET` | Serves `server/static/index.html`; returns HTTP `404` HTML when the file is missing |
| `/api/voice` | `POST` (multipart) | Stateless browser turn (`history=[]`): `10` MB upload cap (HTTP `413`), `< 0.45` s WAV rejected as `audio_too_short`, `30` s timeout per stage (`stt_timeout`, `stt_empty`, `llm_timeout`), returns JSON with base64 24 kHz PCM |

Without hardware, `server/static/index.html` records `audio/webm;codecs=opus`, resamples in-browser via `OfflineAudioContext` to 16 kHz mono 16-bit WAV (44-byte header), posts to `/api/voice`, and plays back 24 kHz PCM via `AudioContext`. For non-localhost access, browsers require HTTPS (guide runs `uvicorn` on port `3003` with a self-signed certificate). Separately, `server/test_client.py` connects to `/xiaozhi/v1/`, sends a 2.0 s 440 Hz sine wave (64,000 bytes PCM encoded into 34 Opus frames of 60 ms), and waits up to 30 s for server responses.

### Result 5: Offline unittest coverage and documented code-vs-guide gaps

Running `python -m unittest discover -s tests -v` executes 27 standard-library tests across 7 test classes (`ServerSyntaxAndStructure`, `ConfigAndFramingMath`, `AudioAndLanguageHelpers`, `EmotionAndLlmFallback`, `XiaoZhiSessionStateMachine`, `PackagingAndAssets`, `EvidenceNumberParity`) with zero Azure calls, zero network access, and no native `libopus` dependency. Details and exclusions are in [`docs/TESTING.md`](docs/TESTING.md).

Code-vs-guide gaps observed in `server/` as of 2026-06-15 (left intact in `server/` so existing code stays unchanged):

- `server/requirements.txt` lists 8 packages including `azure-cognitiveservices-speech>=1.42` (unused in `server/`), while `httpx` imported by `server/azure_speech.py` is installed only transitively through `openai>=1.60`.
- `server/config.py` defaults `AZURE_OPENAI_DEPLOYMENT` to `gpt-4o`, whereas [`docs/GUIDE.md`](docs/GUIDE.md) configures `gpt-4-1-mini`.
- `server/static/index.html` inserts reply strings using `innerHTML` in the demo chat log and carries no client/server auth.
- Live Azure latency, speech accuracy, and physical StackChan run logs are not recorded in this repository.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests (step 1): `python -m unittest discover -s tests`, 27 tests | your machine; measured on Windows with Python 3.13.17 | under 1 second: 0.15 to 0.18 s reported by `unittest`, 0.44 to 0.49 s including interpreter start, 3 runs on 8 December 2026 | no Azure charge |
| Install `libopus` and the Python packages (step 2) | Linux, WSL or a container | not recorded | no Azure charge |
| Create `.env`, sign in and start FastAPI on port `8080` (steps 3 and 4) | your machine | not recorded | no Azure charge: starting the server and `GET /api/health` call no Azure OpenAI deployment |
| Voice turn from StackChan or the WebSocket smoke client (step 5) | StackChan app or your machine, against your Azure OpenAI resource | not recorded; no live latency log is stored | charged by your Azure OpenAI deployments: each turn calls the STT deployment, then the chat and TTS deployments when the transcript is not empty; this repository records no price for them |
| Browser voice demo over HTTPS on port `3003` (step 6) | your machine and a browser, against your Azure OpenAI resource | not recorded | charged by your Azure OpenAI deployments, as in step 5; no price recorded |
| Docker build and run (step 7, optional) | Docker host | not recorded | no Azure charge for the build; voice turns as in step 5 |

Where these come from: the offline-test time was measured on 8 December 2026 by running `python -m unittest discover -s tests` 3 times on Windows with Python 3.13.17; the tests are in [`tests/test_offline.py`](tests/test_offline.py). No other stage has a recorded time: this repository stores no live Azure latency, server start or StackChan run log ([`docs/TESTING.md`](docs/TESTING.md#what-is-not-tested-offline)). No row carries a list price: no Azure VM size is named for the server, so the Linux pay-as-you-go prices read from the Azure Retail Prices API on 8 December 2026 do not apply, and no price of the Azure OpenAI deployments is recorded. The figures do not include storage, network, idle time or the Azure OpenAI charges of voice turns.

## Protocol and Architecture

This section summarizes the hardware voice stack and cloud pipeline; full narrative, ASCII flow, and future roadmap items stay in [`docs/GUIDE.md`](docs/GUIDE.md).

### Device voice stack

StackChan runs on M5Stack [CoreS3](https://docs.m5stack.com/en/core/CoreS3) (ESP32-S3, 240 MHz dual-core, 16 MB Flash, 8 MB PSRAM, dual ES7210 mics, 1 W speaker, 2.0" touch LCD, GC0308 0.3 MP camera, 9-axis IMU, dual servos). The factory firmware uses AI Agent mode over the XiaoZhi device protocol:

| Layer | What the device uses | Source |
|---|---|---|
| Voice entry | Wake word or touch to start an AI Agent conversation; default wake word is `Hi, StackChan` | [M5Stack StackChan documentation](https://docs.m5stack.com/en/StackChan/) |
| Microphone hardware | Dual microphones through the ES7210 audio codec | [M5Stack StackChan documentation](https://docs.m5stack.com/en/StackChan/) |
| Uplink audio | Opus binary frames, mono, 16 kHz, 60 ms per frame (`960` samples) | [xiaozhi-esp32 WebSocket protocol](https://github.com/78/xiaozhi-esp32/blob/main/docs/websocket.md) |
| Control channel | WebSocket JSON messages: `hello`, `listen`, `stt`, `llm`, `tts`, `mcp` | [xiaozhi-esp32 WebSocket protocol](https://github.com/78/xiaozhi-esp32/blob/main/docs/websocket.md) |
| Downlink audio | Server sends Opus binary frames; `server/xiaozhi_handler.py` advertises 24 kHz downlink to match Azure OpenAI TTS PCM | [xiaozhi-esp32 WebSocket protocol](https://github.com/78/xiaozhi-esp32/blob/main/docs/websocket.md) |
| App configuration | StackChan World app configures AI Agent server URL, language, model, voice, speech rate, pitch, and recognition speed | [M5Stack StackChan documentation](https://docs.m5stack.com/en/StackChan/) |

### Architecture and protocol flow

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

In a WebSocket turn, the device sends `hello`, receives `hello` with `session_id` and 24 kHz `audio_params`, streams 60 ms Opus frames between `listen start` and `listen stop`, and receives `stt` text, `llm` emotion, `tts start` / `sentence_start`, 24 kHz Opus audio frames, and `tts stop`. References: [StackChan GitHub](https://github.com/m5stack/StackChan), [xiaozhi-esp32](https://github.com/78/xiaozhi-esp32), [Azure OpenAI Whisper](https://learn.microsoft.com/azure/ai-services/openai/whisper-quickstart), and [Azure OpenAI Text-to-Speech](https://learn.microsoft.com/azure/ai-services/openai/text-to-speech-quickstart).

### Demo-only security boundary

This repository is a demonstration server only. `server/main.py` enables permissive CORS (`allow_origins=["*"]`), does not verify the WebSocket `Authorization` header, does not authenticate `/api/voice` or `/api/health`, and applies no per-client rate limits. Before exposing the server beyond a trusted test network, add reverse-proxy TLS, token validation, and rate limiting.

## Steps

These steps run the offline tests locally and optionally start the server against your own Azure OpenAI deployments.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code and run the 27 offline tests (no Azure or `libopus`) | `git sparse-checkout`, `python -m unittest discover -s tests` | < 1 second |
| 2 | Linux / WSL / container | install `libopus` and Python packages | `sudo apt-get install -y libopus0 libopus-dev`, `pip install -r requirements.txt` | not recorded |
| 3 | your machine | create `.env` with your Azure OpenAI endpoint and deployments | `cp .env.example .env` | not recorded |
| 4 | your machine | sign in with Entra ID and start FastAPI on port `8080` | `az login --use-device-code`, `python main.py` | not recorded |
| 5 | StackChan app or your machine | point StackChan to `/xiaozhi/v1/` or run the WebSocket smoke client | `python test_client.py --url ws://localhost:8080/xiaozhi/v1/` | not recorded |
| 6 | your machine + browser | start HTTPS on port `3003` for the browser demo | `openssl req ...`, `uvicorn main:app --host 0.0.0.0 --port 3003 --ssl-keyfile key.pem --ssl-certfile cert.pem` | not recorded |
| 7 (optional) | Docker host | build and run `server/Dockerfile` (`python:3.12-slim` + `libopus`) | `docker build -t stackchan-server .`, `docker run ...` | not recorded |

Prerequisites:

- **Offline tests only.** Python 3.12+ standard library. No Azure account, `libopus`, or pip packages are needed.
- **Live server runtime.** Python 3.12+, system `libopus0` and `libopus-dev`, and the packages in `server/requirements.txt` (`fastapi>=0.115`, `uvicorn[standard]>=0.34`, `websockets>=14.0`, `openai>=1.60`, `opuslib>=3.0`, `python-dotenv>=1.0`, `azure-identity>=1.19`).
- **Azure resources and auth.** One Azure OpenAI resource with 3 deployments (`gpt-4o-mini-transcribe`, `gpt-4-1-mini` or `gpt-4o`, `gpt-4o-mini-tts`) and an account signed in via Azure CLI (`az login`) with Cognitive Services OpenAI User permission for Entra ID token auth.
- **Client.** Either an M5Stack StackChan with the StackChan World app, a desktop browser over HTTPS (port `3003`), or `server/test_client.py`.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/StackChan-Azure-Voice-Assistant
cd Agents/StackChan-Azure-Voice-Assistant

python -m unittest discover -s tests
```

Expected output (requires no Azure access or third-party packages):

```text
...........................
----------------------------------------------------------------------
Ran 27 tests in <n>s

OK
```

### 2. Install libopus and Python dependencies

```bash
cd server

sudo apt-get install -y libopus0 libopus-dev

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy `server/.env.example` to `server/.env` and set your Azure OpenAI endpoint and deployment names:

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

Leave `AZURE_OPENAI_KEY` empty to use Entra ID tokens across all 3 stages. If `AZURE_OPENAI_DEPLOYMENT` is omitted, `server/config.py` defaults to `gpt-4o`.

### 4. Sign in to Azure and start the server

```bash
az login --use-device-code
python main.py
```

Verify the server started on `http://0.0.0.0:8080` by calling `GET /api/health`. Expected response from `server/main.py`:

```json
{"status": "ok", "version": "0.1.0", "speech_region": "eastasia"}
```

### 5. Connect StackChan or run the WebSocket smoke client

To connect a physical StackChan device in the StackChan World mobile app:

1. Open **Settings -> AI Agent Config**.
2. Set the Server URL to `ws://YOUR_SERVER:8080/xiaozhi/v1/`.
3. Restart StackChan so it connects automatically with stock firmware.

To test the WebSocket handshake without hardware, run `server/test_client.py` from `server/`:

```bash
python test_client.py --url ws://localhost:8080/xiaozhi/v1/
```

Expected opening output from `server/test_client.py`:

```text
← hello reply: {"type": "hello", "transport": "websocket", "session_id": "<uuid>", "audio_params": {"format": "opus", "sample_rate": 24000, "channels": 1, "frame_duration": 60}}
Sending 2 s test tone...
listen-stop sent, waiting for server responses...
```

### 6. Try the HTTPS web demo (no device needed)

Browsers require HTTPS to grant microphone access on non-localhost origins:

```bash
openssl req -x509 -newkey rsa:2048 -keyout key.pem -out cert.pem -days 365 -nodes -subj "/CN=your-server"
uvicorn main:app --host 0.0.0.0 --port 3003 --ssl-keyfile key.pem --ssl-certfile cert.pem
```

Open `https://YOUR_SERVER:3003/`, press and hold the record button, speak for at least 0.45 s, and release to receive the STT transcript, reply, emotion icon, and 24 kHz TTS audio.

### 7. Optional: build and run with Docker

`server/Dockerfile` builds a `python:3.12-slim` image with `libopus0`, `libopus-dev`, and `uvicorn` on port `8080`:

```bash
docker build -t stackchan-server .
docker run --rm -p 8080:8080 --env-file .env stackchan-server
```

Because `server/azure_speech.py` calls `AzureCliCredential`, mount your Azure CLI session directory or supply Entra auth inside the container before sending live voice turns.

### If a step stops

| You see | Do |
|---|---|
| `{"error": "file too large"}` (HTTP `413` from `/api/voice`) | keep browser WAV recordings at or under `10` MB (`MAX_UPLOAD_BYTES` in `server/main.py`) |
| `"reason": "audio_too_short"` from `/api/voice` | hold the record button for at least `0.45` s so the WAV contains valid speech |
| `"reason": "stt_timeout"` or `"reason": "stt_empty"` | check `az login`, `AZURE_OPENAI_ENDPOINT`, and `AZURE_OPENAI_STT_DEPLOYMENT`, then speak closer to the mic (each stage times out after `30` s) |
| `"reason": "llm_timeout"` | check `AZURE_OPENAI_DEPLOYMENT` quota and connectivity to `AZURE_OPENAI_ENDPOINT` (`30` s timeout) |
| HTTP `404` on `/` (`FileNotFoundError` in `server/main.py`) | confirm `server/static/index.html` exists beside `server/main.py` |
| `opuslib` fails to load `libopus`, or `Opus decode error:` / `Opus encode error` | install `libopus0` and `libopus-dev` on Linux, and confirm frames use 16 kHz / 24 kHz mono 60 ms Opus |
| `STT error:`, `TTS error:`, or `LLM error:` (reply falls back to `"抱歉，我现在有点累了，稍后再聊吧"` / `sad`) | run `az login --use-device-code`, confirm `AZURE_OPENAI_ENDPOINT`, and verify all 3 deployment names and RBAC permissions |
| `bad JSON:` in server logs | verify the WebSocket client sends valid UTF-8 JSON for control messages (`hello`, `listen`, `abort`) |
| `Timeout waiting for server.` from `test_client.py` | confirm `main.py` is running and Azure auth works; note that a pure `440` Hz sine wave can transcribe as empty, causing `xiaozhi_handler.py` to reset without sending TTS |
| Browser shows `麦克风权限被拒绝` | serve the page over HTTPS (`uvicorn` on port `3003` with `--ssl-keyfile` and `--ssl-certfile`) or use `localhost` and grant microphone permission |
