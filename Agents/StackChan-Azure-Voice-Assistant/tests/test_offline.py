"""Offline unit tests for StackChan-Azure-Voice-Assistant.

Standard library only (unittest, ast, asyncio, io, json, re, struct, wave).
No Azure credentials, network access, libopus binary, or StackChan hardware
is required.
"""
from __future__ import annotations

import ast
import asyncio
import importlib.util
import io
import json
import os
import pathlib
import re
import struct
import sys
import types
import unittest
import wave
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT / "server"
EXPECTED_SERVER_PY = sorted(
    [
        "azure_llm.py",
        "azure_speech.py",
        "config.py",
        "main.py",
        "opus_codec.py",
        "test_client.py",
        "xiaozhi_handler.py",
    ]
)


def _load_server_module(name: str, stubs: dict[str, types.ModuleType] | None = None):
    """Load server/<name>.py in isolation with temporary sys.modules stubs."""
    path = SERVER_DIR / f"{name}.py"
    unique_name = f"_offline_test_{name}"
    spec = importlib.util.spec_from_file_location(unique_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    patch_map = dict(stubs or {})
    patch_map[unique_name] = mod
    with mock.patch.dict(sys.modules, patch_map):
        spec.loader.exec_module(mod)
    return mod


def _make_dotenv_stub() -> types.ModuleType:
    m = types.ModuleType("dotenv")
    m.load_dotenv = lambda *args, **kwargs: False
    return m


def _make_config_module(env_overrides: dict[str, str] | None = None) -> types.ModuleType:
    clean_env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("AZURE_", "SERVER_", "TTS_"))
    }
    if env_overrides:
        clean_env.update(env_overrides)
    with mock.patch.dict(os.environ, clean_env, clear=True):
        return _load_server_module("config", {"dotenv": _make_dotenv_stub()})


def _make_opuslib_stub(decode_error: bool = False):
    """Build a deterministic opuslib stub that records encoded chunks."""
    m = types.ModuleType("opuslib")

    class OpusError(Exception):
        pass

    class FakeDecoder:
        def __init__(self, sample_rate, channels):
            self.sample_rate = sample_rate
            self.channels = channels
            self.calls = []

        def decode(self, data, frame_size):
            self.calls.append((data, frame_size))
            if decode_error:
                raise OpusError("corrupt frame")
            return data

    class FakeEncoder:
        def __init__(self, sample_rate, channels, app):
            self.sample_rate = sample_rate
            self.channels = channels
            self.app = app
            self.chunks = []

        def encode(self, chunk, frame_size):
            self.chunks.append((chunk, frame_size))
            return b"OPUS:" + struct.pack("<H", len(chunk))

    m.OpusError = OpusError
    m.APPLICATION_AUDIO = 2049
    m.Decoder = FakeDecoder
    m.Encoder = FakeEncoder
    return m


class ServerSyntaxAndStructure(unittest.TestCase):
    """AST validation across every Python source file under server/."""

    def test_all_server_python_files_parse(self):
        found = sorted(p.name for p in SERVER_DIR.glob("*.py"))
        self.assertEqual(found, EXPECTED_SERVER_PY)
        for name in found:
            src = (SERVER_DIR / name).read_text(encoding="utf-8")
            tree = ast.parse(src, filename=name)
            self.assertIsInstance(tree, ast.Module)

    def test_main_routes_and_limits_declared(self):
        src = (SERVER_DIR / "main.py").read_text(encoding="utf-8")
        tree = ast.parse(src, filename="main.py")

        routes = []
        constants = {}
        app_version = None
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id in (
                        "MAX_UPLOAD_BYTES",
                        "ASYNC_TIMEOUT",
                    ):
                        constants[target.id] = eval(
                            compile(ast.Expression(node.value), "main.py", "eval"),
                            {"__builtins__": {}},
                            {},
                        )
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id == "FastAPI":
                    for kw in node.keywords:
                        if kw.arg == "version" and isinstance(kw.value, ast.Constant):
                            app_version = kw.value.value
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
                        if dec.func.attr in ("get", "post", "websocket") and dec.args:
                            arg0 = dec.args[0]
                            if isinstance(arg0, ast.Constant):
                                routes.append((dec.func.attr, arg0.value))

        self.assertEqual(app_version, "0.1.0")
        self.assertEqual(constants["MAX_UPLOAD_BYTES"], 10 * 1024 * 1024)
        self.assertEqual(constants["ASYNC_TIMEOUT"], 30)
        self.assertEqual(
            routes,
            [
                ("get", "/api/health"),
                ("get", "/"),
                ("post", "/api/voice"),
                ("websocket", "/xiaozhi/v1/"),
            ],
        )

    def test_xiaozhi_state_enum_and_thresholds(self):
        src = (SERVER_DIR / "xiaozhi_handler.py").read_text(encoding="utf-8")
        tree = ast.parse(src, filename="xiaozhi_handler.py")

        state_values = {}
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name == "State":
                for item in node.body:
                    if isinstance(item, ast.Assign) and isinstance(item.value, ast.Constant):
                        state_values[item.targets[0].id] = item.value.value

        self.assertEqual(
            state_values,
            {
                "IDLE": "idle",
                "LISTENING": "listening",
                "THINKING": "thinking",
                "SPEAKING": "speaking",
            },
        )
        self.assertIn("len(pcm) < 1920", src)
        self.assertIn("len(self._history) > 20", src)

    def test_requirements_lists_eight_packages(self):
        lines = [
            l.strip()
            for l in (SERVER_DIR / "requirements.txt").read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.strip().startswith("#")
        ]
        self.assertEqual(len(lines), 8)
        joined = "\n".join(lines)
        for pkg in ("fastapi", "uvicorn", "websockets", "openai", "opuslib", "python-dotenv", "azure-identity"):
            self.assertIn(pkg, joined)


class ConfigAndFramingMath(unittest.TestCase):
    """Config defaults, env overrides, and Opus 60 ms framing math."""

    def test_config_defaults_with_clean_env(self):
        cfg = _make_config_module()
        self.assertEqual(cfg.OPUS_SAMPLE_RATE, 16000)
        self.assertEqual(cfg.OPUS_CHANNELS, 1)
        self.assertEqual(cfg.OPUS_FRAME_DURATION_MS, 60)
        self.assertEqual(cfg.OPUS_FRAME_SIZE, 960)
        self.assertEqual(cfg.TTS_SAMPLE_RATE, 24000)
        self.assertEqual(cfg.TTS_FRAME_SIZE, 1440)
        self.assertEqual(cfg.SERVER_HOST, "0.0.0.0")
        self.assertEqual(cfg.SERVER_PORT, 8080)
        self.assertEqual(cfg.AZURE_SPEECH_REGION, "eastasia")
        self.assertEqual(cfg.AZURE_SPEECH_LANGUAGE, "zh-CN")
        self.assertEqual(cfg.AZURE_OPENAI_DEPLOYMENT, "gpt-4o")
        self.assertEqual(cfg.AZURE_OPENAI_STT_DEPLOYMENT, "gpt-4o-mini-transcribe")
        self.assertEqual(cfg.AZURE_OPENAI_TTS_DEPLOYMENT, "gpt-4o-mini-tts")
        self.assertEqual(cfg.AZURE_OPENAI_AUDIO_API_VERSION, "2025-04-01-preview")
        self.assertEqual(cfg.AZURE_OPENAI_API_VERSION, "2024-12-01-preview")

    def test_config_env_overrides(self):
        cfg = _make_config_module(
            {
                "SERVER_PORT": "3003",
                "TTS_SAMPLE_RATE": "16000",
                "AZURE_OPENAI_DEPLOYMENT": "gpt-4-1-mini",
            }
        )
        self.assertEqual(cfg.SERVER_PORT, 3003)
        self.assertEqual(cfg.TTS_SAMPLE_RATE, 16000)
        self.assertEqual(cfg.TTS_FRAME_SIZE, 960)
        self.assertEqual(cfg.AZURE_OPENAI_DEPLOYMENT, "gpt-4-1-mini")

    def test_opus_encoder_chunking_and_zero_padding(self):
        opus_stub = _make_opuslib_stub()
        mod = _load_server_module("opus_codec", {"opuslib": opus_stub})

        enc24 = mod.OpusEncoder(sample_rate=24000, channels=1)
        self.assertEqual(enc24.frame_size, 1440)
        # 24 kHz * 60 ms * 2 bytes = 2880 bytes/frame; 3000 bytes -> 2 frames, padded to 5760 bytes
        frames = enc24.encode_all(b"\x01" * 3000)
        self.assertEqual(len(frames), 2)
        self.assertEqual(len(enc24._enc.chunks[0][0]), 2880)
        self.assertEqual(len(enc24._enc.chunks[1][0]), 2880)
        self.assertEqual(enc24._enc.chunks[1][0][:120], b"\x01" * 120)
        self.assertEqual(enc24._enc.chunks[1][0][120:], b"\x00" * (2880 - 120))

        enc16 = mod.OpusEncoder(sample_rate=16000, channels=1)
        self.assertEqual(enc16.frame_size, 960)
        frames16 = enc16.encode_all(b"\x02" * 1920)
        self.assertEqual(len(frames16), 1)
        self.assertEqual(len(enc16._enc.chunks[0][0]), 1920)

    def test_opus_decoder_returns_none_on_opus_error(self):
        ok_mod = _load_server_module("opus_codec", {"opuslib": _make_opuslib_stub(decode_error=False)})
        dec_ok = ok_mod.OpusDecoder(16000, 1)
        self.assertEqual(dec_ok.frame_size, 960)
        self.assertEqual(dec_ok.decode(b"abc"), b"abc")

        err_mod = _load_server_module("opus_codec", {"opuslib": _make_opuslib_stub(decode_error=True)})
        dec_err = err_mod.OpusDecoder(16000, 1)
        self.assertIsNone(dec_err.decode(b"bad"))


class AudioAndLanguageHelpers(unittest.TestCase):
    """Pure WAV wrapping, Whisper language normalization, STT/TTS request logic, and smoke-client tone."""

    def _load_speech_module(self, post_fn):
        cfg = _make_config_module(
            {"AZURE_OPENAI_ENDPOINT": "https://example.cognitiveservices.azure.com/"}
        )
        httpx_stub = types.ModuleType("httpx")
        httpx_stub.post = post_fn

        azure_pkg = types.ModuleType("azure")
        identity_mod = types.ModuleType("azure.identity")

        class FakeCred:
            def get_token(self, scope):
                return types.SimpleNamespace(token="fake-entra-token", scope=scope)

        identity_mod.AzureCliCredential = FakeCred
        azure_pkg.identity = identity_mod

        return _load_server_module(
            "azure_speech",
            {
                "config": cfg,
                "httpx": httpx_stub,
                "azure": azure_pkg,
                "azure.identity": identity_mod,
            },
        )

    def test_pcm_to_wav_header_and_payload(self):
        speech = self._load_speech_module(lambda *a, **kw: None)
        pcm = b"\x10\x00" * 960  # 1920 bytes = 60 ms at 16 kHz
        wav_bytes = speech._pcm_to_wav(pcm, sample_rate=16000)
        self.assertTrue(wav_bytes.startswith(b"RIFF"))
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            self.assertEqual(wf.getnchannels(), 1)
            self.assertEqual(wf.getsampwidth(), 2)
            self.assertEqual(wf.getframerate(), 16000)
            self.assertEqual(wf.readframes(wf.getnframes()), pcm)

        wav24 = speech._pcm_to_wav(pcm, sample_rate=24000)
        with wave.open(io.BytesIO(wav24), "rb") as wf:
            self.assertEqual(wf.getframerate(), 24000)

    def test_normalize_whisper_language(self):
        speech = self._load_speech_module(lambda *a, **kw: None)
        self.assertEqual(speech._normalize_whisper_language("zh-CN"), "zh")
        self.assertEqual(speech._normalize_whisper_language("en-US"), "en")
        self.assertEqual(speech._normalize_whisper_language("  JA  "), "ja")
        self.assertIsNone(speech._normalize_whisper_language(""))
        self.assertIsNone(speech._normalize_whisper_language("   "))

    def test_recognize_speech_two_pass_fallback_and_wav_passthrough(self):
        calls = []

        def fake_post(url, **kwargs):
            calls.append((url, kwargs["data"], kwargs["files"]["file"][1]))

            class Resp:
                def raise_for_status(self):
                    return None

                def json(self):
                    # Pass 1 with language hint returns empty; pass 2 without hint succeeds
                    return {"text": "" if "language" in kwargs["data"] else "你好 StackChan"}

            return Resp()

        speech = self._load_speech_module(fake_post)
        raw_wav = speech._pcm_to_wav(b"\x00\x00" * 960, 16000)
        text = speech.recognize_speech(raw_wav)

        self.assertEqual(text, "你好 StackChan")
        self.assertEqual(len(calls), 2)
        self.assertIn("/openai/deployments/gpt-4o-mini-transcribe/audio/transcriptions?api-version=2025-04-01-preview", calls[0][0])
        self.assertEqual(calls[0][1].get("language"), "zh")
        self.assertNotIn("language", calls[1][1])
        # Existing RIFF WAV passed straight through without double-wrapping
        self.assertEqual(calls[0][2], raw_wav)

    def test_synthesize_speech_payload_and_error_recovery(self):
        captured = {}

        def fake_post(url, **kwargs):
            captured["url"] = url
            captured["json"] = kwargs["json"]
            captured["headers"] = kwargs["headers"]
            captured["timeout"] = kwargs["timeout"]
            return types.SimpleNamespace(raise_for_status=lambda: None, content=b"\x01\x02" * 400)

        speech = self._load_speech_module(fake_post)
        pcm = speech.synthesize_speech("测试语音")
        self.assertEqual(len(pcm), 800)
        self.assertIn("/openai/deployments/gpt-4o-mini-tts/audio/speech?api-version=2025-04-01-preview", captured["url"])
        self.assertEqual(captured["json"]["voice"], "alloy")
        self.assertEqual(captured["json"]["response_format"], "pcm")
        self.assertEqual(captured["timeout"], 30)
        self.assertEqual(captured["headers"]["Authorization"], "Bearer fake-entra-token")

        def fail_post(*args, **kwargs):
            raise RuntimeError("network down")

        speech_err = self._load_speech_module(fail_post)
        self.assertEqual(speech_err.synthesize_speech("hello"), b"")

    def test_generate_sine_pcm_and_frame_count(self):
        ws_stub = types.ModuleType("websockets")
        opus_stub = _make_opuslib_stub()
        client = _load_server_module("test_client", {"websockets": ws_stub, "opuslib": opus_stub})

        pcm = client.generate_sine_pcm(440.0, 2.0)
        self.assertEqual(len(pcm), 64000)  # 16000 Hz * 2 s * 2 bytes
        samples = struct.unpack(f"<{len(pcm) // 2}h", pcm)
        self.assertLessEqual(max(samples), 3000)
        self.assertGreaterEqual(min(samples), -3000)

        frames = client.pcm_to_opus_frames(pcm)
        self.assertEqual(len(frames), 34)  # ceil(64000 / 1920) = 34 frames of 60 ms


class EmotionAndLlmFallback(unittest.TestCase):
    """LLM emotion validation, JSON-mode parameters, and fallback behavior."""

    def _load_llm_module(self, response_content: str | None = None, raise_exc: Exception | None = None):
        cfg = _make_config_module(
            {
                "AZURE_OPENAI_ENDPOINT": "https://example.cognitiveservices.azure.com/",
                "AZURE_OPENAI_KEY": "dummy-key-for-offline-test",
                "AZURE_OPENAI_DEPLOYMENT": "gpt-4-1-mini",
            }
        )
        captured_calls = []

        class FakeCompletions:
            def create(self, **kwargs):
                captured_calls.append(kwargs)
                if raise_exc is not None:
                    raise raise_exc
                msg = types.SimpleNamespace(content=response_content)
                return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

        class FakeAzureOpenAI:
            def __init__(self, **kwargs):
                self.init_kwargs = kwargs
                self.chat = types.SimpleNamespace(completions=FakeCompletions())

        openai_stub = types.ModuleType("openai")
        openai_stub.AzureOpenAI = FakeAzureOpenAI
        mod = _load_server_module("azure_llm", {"config": cfg, "openai": openai_stub})
        return mod, captured_calls

    def test_valid_emotions_match_web_ui(self):
        llm, _ = self._load_llm_module('{"text": "hi", "emotion": "happy"}')
        html = (SERVER_DIR / "static" / "index.html").read_text(encoding="utf-8")
        m = re.search(r"const EMOTIONS\s*=\s*\{([^}]+)\}", html, re.S)
        self.assertIsNotNone(m)
        html_keys = set(re.findall(r"\b([a-z]+)\s*:", m.group(1)))
        self.assertEqual(len(llm.VALID_EMOTIONS), 8)
        self.assertEqual(llm.VALID_EMOTIONS, html_keys)

    def test_chat_valid_json_and_all_eight_emotions(self):
        for emo in ("happy", "sad", "surprised", "angry", "neutral", "laughing", "shy", "confused"):
            llm, calls = self._load_llm_module(json.dumps({"text": f"reply-{emo}", "emotion": emo}))
            text, got = llm.chat("你好", [])
            self.assertEqual(text, f"reply-{emo}")
            self.assertEqual(got, emo)
            self.assertEqual(calls[-1]["model"], "gpt-4-1-mini")
            self.assertEqual(calls[-1]["temperature"], 0.7)
            self.assertEqual(calls[-1]["max_tokens"], 256)
            self.assertEqual(calls[-1]["response_format"], {"type": "json_object"})

    def test_chat_unknown_emotion_and_malformed_json_fallback(self):
        llm_unknown, _ = self._load_llm_module('{"text": "ok", "emotion": "excited"}')
        self.assertEqual(llm_unknown.chat("test", []), ("ok", "neutral"))

        llm_bad_json, _ = self._load_llm_module("plain reply without json")
        self.assertEqual(llm_bad_json.chat("test", []), ("plain reply without json", "neutral"))

        llm_empty, _ = self._load_llm_module("")
        self.assertEqual(llm_empty.chat("test", []), ("嗯，我没听清楚呢", "neutral"))

    def test_chat_runtime_exception_returns_sad_fallback(self):
        llm_err, _ = self._load_llm_module(raise_exc=RuntimeError("boom"))
        self.assertEqual(llm_err.chat("test", []), ("抱歉，我现在有点累了，稍后再聊吧", "sad"))


class XiaoZhiSessionStateMachine(unittest.TestCase):
    """Async XiaoZhi WebSocket state machine without network or libopus."""

    def _load_handler(self, stt_fn=None, chat_fn=None, tts_fn=None):
        cfg = _make_config_module()
        fastapi_stub = types.ModuleType("fastapi")
        fastapi_stub.WebSocket = object

        speech_stub = types.ModuleType("azure_speech")
        speech_stub.recognize_speech = stt_fn or (lambda pcm: "今天天气怎么样")
        speech_stub.synthesize_speech = tts_fn or (lambda text: b"\x01\x02" * 1440)  # 2880 B = 1 frame @ 24 kHz

        llm_stub = types.ModuleType("azure_llm")
        llm_stub.chat = chat_fn or (lambda text, history: ("今天天气很不错！", "happy"))

        opus_mod = _load_server_module("opus_codec", {"opuslib": _make_opuslib_stub()})

        handler = _load_server_module(
            "xiaozhi_handler",
            {
                "config": cfg,
                "fastapi": fastapi_stub,
                "azure_speech": speech_stub,
                "azure_llm": llm_stub,
                "opus_codec": opus_mod,
            },
        )
        return handler

    class _FakeWebSocket:
        def __init__(self):
            self.sent_text: list[dict] = []
            self.sent_bytes: list[bytes] = []

        async def send_text(self, raw: str):
            self.sent_text.append(json.loads(raw))

        async def send_bytes(self, data: bytes):
            self.sent_bytes.append(data)

    def test_hello_handshake_advertises_24khz_opus(self):
        handler = self._load_handler()
        ws = self._FakeWebSocket()
        session = handler.XiaoZhiSession(ws, device_id="AA:BB:CC:DD:EE:FF")

        asyncio.run(session._on_text(json.dumps({"type": "hello", "version": 1})))

        self.assertEqual(len(ws.sent_text), 1)
        reply = ws.sent_text[0]
        self.assertEqual(reply["type"], "hello")
        self.assertEqual(reply["transport"], "websocket")
        self.assertEqual(reply["session_id"], session.session_id)
        self.assertEqual(
            reply["audio_params"],
            {"format": "opus", "sample_rate": 24000, "channels": 1, "frame_duration": 60},
        )

    def test_binary_ignored_when_idle_and_abort_resets(self):
        handler = self._load_handler()
        ws = self._FakeWebSocket()
        session = handler.XiaoZhiSession(ws)

        async def scenario():
            await session._on_binary(b"\x01" * 100)
            self.assertEqual(len(session._pcm_buf), 0)

            await session._on_text(json.dumps({"type": "listen", "state": "start", "mode": "manual"}))
            self.assertEqual(session.state, handler.State.LISTENING)
            await session._on_binary(b"\x01" * 100)
            self.assertEqual(len(session._pcm_buf), 100)

            await session._on_text(json.dumps({"type": "abort"}))
            self.assertEqual(session.state, handler.State.IDLE)
            self.assertEqual(len(session._pcm_buf), 0)

        asyncio.run(scenario())

    def test_short_pcm_under_1920_bytes_skips_stt(self):
        stt_called = []
        handler = self._load_handler(stt_fn=lambda pcm: stt_called.append(len(pcm)) or "hi")
        ws = self._FakeWebSocket()
        session = handler.XiaoZhiSession(ws)

        async def scenario():
            await session._on_text(json.dumps({"type": "listen", "state": "start"}))
            await session._on_binary(b"\x00" * 1919)
            await session._on_text(json.dumps({"type": "listen", "state": "stop"}))

        asyncio.run(scenario())
        self.assertEqual(stt_called, [])
        self.assertEqual(ws.sent_text, [])
        self.assertEqual(session.state, handler.State.IDLE)

    def test_full_turn_sequence_and_20_message_history_cap(self):
        turn_counter = [0]

        def fake_stt(pcm):
            turn_counter[0] += 1
            return f"问题 {turn_counter[0]}"

        handler = self._load_handler(stt_fn=fake_stt)
        ws = self._FakeWebSocket()
        session = handler.XiaoZhiSession(ws)

        async def run_turns():
            with mock.patch("asyncio.sleep", new=mock.AsyncMock()):
                for _ in range(12):
                    await session._on_text(json.dumps({"type": "listen", "state": "start"}))
                    await session._on_binary(b"\x01" * 1920)
                    await session._on_text(json.dumps({"type": "listen", "state": "stop"}))

        asyncio.run(run_turns())

        # Check first turn message ordering: stt -> llm -> tts(start) -> tts(sentence_start) -> tts(stop)
        first_five = [(m["type"], m.get("state", m.get("emotion", ""))) for m in ws.sent_text[:5]]
        self.assertEqual(
            first_five,
            [
                ("stt", ""),
                ("llm", "happy"),
                ("tts", "start"),
                ("tts", "sentence_start"),
                ("tts", "stop"),
            ],
        )
        self.assertEqual(len(ws.sent_bytes), 12)  # 1 Opus frame per turn
        self.assertEqual(session.state, handler.State.IDLE)
        self.assertEqual(len(session._history), 20)
        self.assertEqual(session._history[0]["content"], "问题 3")
        self.assertEqual(session._history[-2]["content"], "问题 12")


class PackagingAndAssets(unittest.TestCase):
    """Checks .env.example, Dockerfile, and static/index.html consistency."""

    def test_env_example_contains_required_keys(self):
        env_text = (SERVER_DIR / ".env.example").read_text(encoding="utf-8")
        keys = {
            line.split("=", 1)[0].strip()
            for line in env_text.splitlines()
            if "=" in line and not line.strip().startswith("#")
        }
        expected = {
            "AZURE_SPEECH_REGION",
            "AZURE_SPEECH_LANGUAGE",
            "AZURE_OPENAI_ENDPOINT",
            "AZURE_OPENAI_DEPLOYMENT",
            "AZURE_OPENAI_STT_DEPLOYMENT",
            "AZURE_OPENAI_TTS_DEPLOYMENT",
            "AZURE_OPENAI_AUDIO_API_VERSION",
            "AZURE_OPENAI_API_VERSION",
            "SERVER_HOST",
            "SERVER_PORT",
            "TTS_SAMPLE_RATE",
        }
        self.assertTrue(expected.issubset(keys), f"Missing keys: {expected - keys}")

    def test_dockerfile_base_libopus_and_entrypoint(self):
        df = (SERVER_DIR / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("FROM python:3.12-slim", df)
        self.assertIn("libopus0", df)
        self.assertIn("libopus-dev", df)
        self.assertIn("EXPOSE 8080", df)
        self.assertIn('"uvicorn", "main:app"', df)

    def test_web_demo_html_targets_voice_api_and_sample_rates(self):
        html = (SERVER_DIR / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn("fetch('/api/voice'", html)
        self.assertIn("16000", html)
        self.assertIn("24000", html)
        self.assertIn("44 + pcm.length * 2", html)


class EvidenceNumberParity(unittest.TestCase):
    """Verifies README results numbers are grounded in server/ and docs."""

    def test_readme_pair_has_five_questions_and_five_results(self):
        for fname, sec_p, sec_r in (
            ("README.md", "## Purpose", "## Results"),
            ("README-CN.md", "## 目的", "## 实现效果"),
        ):
            text = (ROOT / fname).read_text(encoding="utf-8")
            p_part = text.split(sec_p, 1)[1].split(sec_r, 1)[0]
            r_part = text.split(sec_r, 1)[1].split("\n## ", 1)[0]
            q_items = re.findall(r"(?m)^\d+\.\s+", p_part)
            r_items = re.findall(r"(?m)^\d+\.\s+", r_part)
            self.assertEqual(len(q_items), 5, f"{fname} expected 5 questions")
            self.assertEqual(len(r_items), 5, f"{fname} expected 5 results")

    def test_key_numbers_grounded_in_server_code(self):
        cfg = _make_config_module()
        main_src = (SERVER_DIR / "main.py").read_text(encoding="utf-8")
        handler_src = (SERVER_DIR / "xiaozhi_handler.py").read_text(encoding="utf-8")
        llm_src = (SERVER_DIR / "azure_llm.py").read_text(encoding="utf-8")
        speech_src = (SERVER_DIR / "azure_speech.py").read_text(encoding="utf-8")

        self.assertEqual(cfg.OPUS_SAMPLE_RATE, 16000)
        self.assertEqual(cfg.TTS_SAMPLE_RATE, 24000)
        self.assertEqual(cfg.OPUS_FRAME_DURATION_MS, 60)
        self.assertEqual(cfg.OPUS_FRAME_SIZE, 960)
        self.assertEqual(cfg.TTS_FRAME_SIZE, 1440)
        self.assertEqual(cfg.SERVER_PORT, 8080)
        self.assertAlmostEqual(cfg.OPUS_FRAME_DURATION_MS * 0.8, 48.0)
        self.assertIn("1920", handler_src)
        self.assertIn("> 20", handler_src)
        self.assertIn("0.45", main_src)
        self.assertIn("413", main_src)
        self.assertIn("ASYNC_TIMEOUT = 30", main_src)
        self.assertIn("10 * 1024 * 1024", main_src)
        self.assertIn("temperature=0.7", llm_src)
        self.assertIn("max_tokens=256", llm_src)
        self.assertIn("timeout=30", speech_src)

    def test_readme_and_docs_declare_exact_test_count(self):
        loader = unittest.TestLoader()
        suite = loader.loadTestsFromModule(sys.modules[__name__])
        total = suite.countTestCases()
        self.assertEqual(total, 27)
        for rel in ("README.md", "README-CN.md", "docs/TESTING.md", "docs/TESTING_CN.md"):
            content = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn(str(total), content, f"{rel} does not mention test count {total}")


if __name__ == "__main__":
    unittest.main()
