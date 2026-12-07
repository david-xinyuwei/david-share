# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page documents what the offline tests and live smoke checks verify, how to run them, and what has not been tested in this repository.

## Checks at a glance

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline unit tests | `python -m unittest discover -s tests -v` | Python 3.12+ standard library only | AST validity of all 7 Python files under `server/`; config defaults and env overrides; Opus 60 ms framing and zero-padding math; WAV header wrapping and Whisper language normalization; two-pass STT fallback and TTS request shape; 8-emotion validation and LLM fallback; XiaoZhi WebSocket state machine and 20-message history cap; packaging assets and README number parity | that Azure accepts live requests, that `libopus` encodes real speech, or that physical StackChan hardware connects |
| Server health check | `curl http://localhost:8080/api/health` | running `server/main.py` (`libopus` + `requirements.txt` + `az login`) | FastAPI server starts on port `8080` and responds with `status: "ok"` and version `0.1.0` | that Azure OpenAI STT, LLM, or TTS deployments are reachable |
| WebSocket smoke client | `python server/test_client.py --url ws://localhost:8080/xiaozhi/v1/` | running server + `libopus` + `websockets` + `opuslib` + Azure OpenAI deployments | `/xiaozhi/v1/` completes the `hello` handshake and accepts 34 Opus frames of 2.0 s 440 Hz PCM; if STT transcribes non-empty text, the full STT -> LLM -> TTS loop runs | speech recognition quality on human voice (a 440 Hz sine wave can transcribe as empty, causing the server to reset without sending TTS) |
| Browser voice demo | open `https://<host>:3003/` after starting `uvicorn` with TLS | running HTTPS server + Azure OpenAI deployments + browser microphone | `POST /api/voice` accepts 16 kHz WAV upload and returns STT text, LLM reply, emotion, and 24 kHz base64 PCM playback | XiaoZhi WebSocket framing or physical StackChan device compatibility |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 27 tests in [`tests/test_offline.py`](../tests/test_offline.py) use only the Python standard library and make no network, Azure, `libopus`, or hardware calls. Where a module under `server/` imports third-party packages (`dotenv`, `opuslib`, `httpx`, `openai`, `azure.identity`, `fastapi`, `websockets`) at import time, the test harness injects temporary in-memory stubs via `unittest.mock.patch.dict(sys.modules, ...)` and executes the real source files under `server/`.

| Test class | Tests | What it asserts |
|---|---|---|
| `ServerSyntaxAndStructure` | 4 | all 7 Python files under `server/` parse cleanly with `ast.parse`; `server/main.py` declares version `0.1.0`, `MAX_UPLOAD_BYTES = 10 MiB`, `ASYNC_TIMEOUT = 30`, and all 4 routes (`/api/health`, `/`, `/api/voice`, `/xiaozhi/v1/`); `server/xiaozhi_handler.py` defines all 4 `State` values (`idle`, `listening`, `thinking`, `speaking`), the 1,920-byte minimum PCM guard, and the 20-message history cap; `server/requirements.txt` lists all 8 packages |
| `ConfigAndFramingMath` | 4 | `server/config.py` loads all expected defaults with a clean environment (`16000` Hz uplink, `960` samples/frame, `24000` Hz downlink, `1440` samples/frame, port `8080`, `gpt-4o`, `gpt-4o-mini-transcribe`, `gpt-4o-mini-tts`, `2025-04-01-preview`, `2024-12-01-preview`); environment overrides recalculate `TTS_FRAME_SIZE`; `OpusEncoder.encode_all` splits 24 kHz PCM into 2,880-byte frames with zero-byte tail padding and 16 kHz PCM into 1,920-byte frames; `OpusDecoder.decode` returns `None` on `OpusError` |
| `AudioAndLanguageHelpers` | 5 | `_pcm_to_wav` writes valid RIFF/WAVE headers for 16 kHz and 24 kHz 16-bit mono PCM without altering payload bytes; `_normalize_whisper_language` maps `zh-CN` -> `zh`, `en-US` -> `en`, trims whitespace, and returns `None` on empty input; `recognize_speech` passes existing `RIFF` WAV input straight through and retries without `language` when pass 1 returns empty; `synthesize_speech` posts `voice="alloy"` and `response_format="pcm"` with a 30 s timeout and returns `b""` on error; `generate_sine_pcm(440.0, 2.0)` produces 64,000 bytes within `[-3000, 3000]` and `pcm_to_opus_frames` splits it into 34 frames |
| `EmotionAndLlmFallback` | 4 | `VALID_EMOTIONS` in `server/azure_llm.py` has 8 entries matching the `EMOTIONS` keys in `server/static/index.html`; `chat()` passes `temperature=0.7`, `max_tokens=256`, and `response_format={"type": "json_object"}` and accepts all 8 emotions; unknown emotions, malformed JSON, and empty responses fall back to `neutral`; runtime exceptions return the fallback Chinese text and `sad` |
| `XiaoZhiSessionStateMachine` | 4 | `hello` replies with `transport="websocket"`, `session_id`, and `audio_params` (`opus`, `24000` Hz, `1` ch, `60` ms); binary frames are ignored outside `LISTENING` and `abort` resets to `IDLE` with an empty buffer; PCM shorter than 1,920 bytes skips STT and resets; a full turn sends `stt` -> `llm` -> `tts:start` -> `tts:sentence_start` -> binary Opus frames -> `tts:stop`, returns to `IDLE`, and caps `_history` at 20 messages across 12 turns |
| `PackagingAndAssets` | 3 | `server/.env.example` defines all required environment variables; `server/Dockerfile` uses `python:3.12-slim`, installs `libopus0` and `libopus-dev`, exposes `8080`, and runs `uvicorn main:app`; `server/static/index.html` posts to `/api/voice`, resamples to `16000` Hz with a 44-byte WAV header, and plays `24000` Hz PCM |
| `EvidenceNumberParity` | 3 | `README.md` and `README-CN.md` each contain 5 numbered questions and 5 numbered results; key numeric constants cited in the README match `server/` source code; `README.md`, `README-CN.md`, `docs/TESTING.md`, and `docs/TESTING_CN.md` all declare the exact collected test count (`27`) |

## What is not tested offline

- **Real Azure OpenAI calls and Entra ID sign-in.** Offline tests stub `AzureCliCredential`, `httpx.post`, and `AzureOpenAI`. Token acquisition (`az login`), Azure RBAC permissions, model deployment availability, and end-to-end STT/LLM/TTS latency are not exercised offline and have no recorded logs in this repository.
- **Native `libopus` codec behavior.** `OpusDecoder` and `OpusEncoder` frame slicing and error handling are tested against a stub, not against the native `libopus0` shared library.
- **Physical StackChan hardware and HTTPS browser capture.** No physical M5Stack CoreS3 / StackChan device connection log, ESP32-S3 playback capture, or browser Web Audio test is recorded in this repository.
- **Unimplemented roadmap items.** `mcp` messages, authentication, rate limiting, camera emotion recognition, speaker diarization, and servo control are not implemented in `server/` and are not tested.
