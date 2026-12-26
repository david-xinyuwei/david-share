"""Thermal 3D Modeling Studio as a Microsoft Foundry hosted agent (image-based deployment).

One container, two listeners:

  127.0.0.1:3005  the studio backend exactly as it runs on the VM (uvicorn studio_boot:app; app.py is unchanged)
  0.0.0.0:8088    the Foundry agent host (azure-ai-agentserver), with two protocols on the same process:

    POST /invocations   the studio's own API, for the web front. The body is a JSON envelope
                            {"method": "POST", "path": "/api/cad", "query": "", "json": {...}, "user": "...", "role": "visitor"}
                        that is replayed against the backend; the answer (SSE, JSON or a file) is streamed back unchanged.
    POST /responses     one request in plain language. GPT-6 writes the three.js page (Track A), then the CadQuery script
                        that OpenCascade builds into a STEP solid (Track B); the files are left in the session's files.

Why a relay and not new handlers: every live route of the studio already is a streaming HTTP endpoint with its own
validation, retries and heartbeats. Replaying the request keeps one implementation for the VM and for the agent.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, AsyncIterator
from urllib.parse import parse_qsl, quote

import aiohttp
from azure.ai.agentserver.invocations import InvocationAgentServerHost
from azure.ai.agentserver.responses import CreateResponse, ResponseContext, ResponseEventStream, ResponsesAgentServerHost
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("studio.agent")

HOSTED_DIR = Path(__file__).resolve().parent
APP_DIR = HOSTED_DIR.parent
BACKEND_PORT = int(os.getenv("STUDIO_BACKEND_PORT", "3005"))
BACKEND = f"http://127.0.0.1:{BACKEND_PORT}"
RELAY_TOKEN = secrets.token_hex(32)          # known to this process and its backend child only
PROBE_ENABLED = os.getenv("STUDIO_PROBE", "0") == "1"
RESPONSES_EFFORT = os.getenv("RESPONSES_REASONING_EFFORT", "low")
BOOT = time.time()

# What the web front may replay. Sign-in, saved examples and static files never come here: the front serves them itself.
ALLOWED = re.compile(r"^(/healthz|/api/me|/api/(generate|selfcheck|cad|render|render/mai|concept|proposal|connection/test)"
                     r"|/api/cad/file/[0-9a-f]{12}/[A-Za-z0-9_.]{1,40})$")
PASS_RESPONSE_HEADERS = ("content-disposition", "cache-control", "x-proposal-narrative", "x-proposal-tokens")


class StudioHost(InvocationAgentServerHost, ResponsesAgentServerHost):
    """Invocations and Responses on one host, one session and one process."""


host = StudioHost()


# ----------------------------------------------------------------------------------------------- storage
def files_dir() -> Path:
    """Root of the session's files. The Session Files API of a hosted agent addresses paths relative to the session's
    home directory, so that is the default; STUDIO_FILES_DIR overrides it (local runs)."""
    return Path(os.getenv("STUDIO_FILES_DIR") or Path.home())


def prepare_storage() -> dict[str, str]:
    """STEP jobs go to $HOME/cad_out: the platform keeps $HOME when a session is suspended and resumed, not the image's
    own file system. app.py writes to <app>/cad_out, so that path becomes a link. An existing non-empty directory is kept."""
    home = Path.home()
    info = {"home": str(home)}
    target, link = home / "cad_out", APP_DIR / "cad_out"
    try:
        if link.is_symlink():
            Path(os.readlink(link)).mkdir(parents=True, exist_ok=True)
            info["cad_out"] = f"symlink -> {os.readlink(link)}"
        elif link.is_dir() and any(link.iterdir()):
            info["cad_out"] = "plain directory (not empty, kept)"
        else:
            target.mkdir(parents=True, exist_ok=True)
            if link.is_dir():
                link.rmdir()
            link.symlink_to(target, target_is_directory=True)
            info["cad_out"] = f"symlink -> {target}"
    except OSError as e:
        info["cad_out"] = f"plain directory ({type(e).__name__}: {e})"
    return info


STORAGE: dict[str, str] = {}


# ----------------------------------------------------------------------------------------------- backend child
class Backend:
    """The studio backend as a child process on the loopback interface; restarted once if it has exited."""

    def __init__(self) -> None:
        self.proc: subprocess.Popen | None = None
        self.ready = False
        self.restarts = 0
        self.lock = asyncio.Lock()
        self.http: aiohttp.ClientSession | None = None

    def spawn(self) -> None:
        env = dict(os.environ)
        env.update(STUDIO_RELAY_TOKEN=RELAY_TOKEN, PYTHONUNBUFFERED="1")
        env.setdefault("STUDIO_HOSTED", "1")
        env.setdefault("PORTAL_SESSION_SECRET", secrets.token_hex(32))
        env["PYTHONPATH"] = os.pathsep.join(p for p in (str(APP_DIR), str(HOSTED_DIR), env.get("PYTHONPATH", "")) if p)
        self.ready = False
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "studio_boot:app", "--host", "127.0.0.1", "--port", str(BACKEND_PORT),
             "--no-server-header"], cwd=str(APP_DIR), env=env)
        log.info("studio backend started pid=%s port=%s", self.proc.pid, BACKEND_PORT)

    def client(self) -> aiohttp.ClientSession:
        if self.http is None or self.http.closed:
            # No total timeout: one STEP job can stream for 12 minutes. The backend sends a heartbeat every 15 s.
            self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=600))
        return self.http

    async def healthy(self) -> bool:
        try:
            async with self.client().get(f"{BACKEND}/healthz", timeout=aiohttp.ClientTimeout(total=3)) as r:
                return r.status == 200
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
            return False

    async def ensure(self, timeout: float = 120) -> None:
        if self.ready and self.proc is not None and self.proc.poll() is None:
            return
        async with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                if self.proc is not None:
                    self.restarts += 1
                    log.warning("studio backend exited with code %s; restarting", self.proc.returncode)
                self.spawn()
            deadline = time.time() + timeout
            while time.time() < deadline:
                if self.proc.poll() is not None:
                    raise RuntimeError(f"the studio backend exited with code {self.proc.returncode} while starting")
                if await self.healthy():
                    self.ready = True
                    return
                await asyncio.sleep(0.4)
            raise RuntimeError(f"the studio backend did not answer /healthz within {timeout:.0f} s")

    async def stop(self) -> None:
        if self.http is not None and not self.http.closed:
            await self.http.close()
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()


backend = Backend()


def relay_headers(user: str, role: str) -> dict[str, str]:
    # Uncompressed on the loopback: the client here unpacks a gzip answer, and the relay would pass on its compressed length, so that a
    # small download such as the proposal arrived cut off.
    return {"x-studio-relay": RELAY_TOKEN, "x-studio-user": quote(user or "relay", safe="")[:128], "x-studio-role": role or "visitor",
            "accept-encoding": "identity"}


# ----------------------------------------------------------------------------------------------- Invocations: relay
def safe_session_file(name: str) -> Path:
    root = files_dir().resolve()
    path = (root / name).resolve()
    if root not in path.parents:
        raise ValueError("body_file must stay inside the session's files")
    return path


@host.invoke_handler
async def invoke(request: Request) -> Response:
    raw = await request.body()
    try:
        envelope = json.loads(raw) if raw else {}
    except ValueError:
        return JSONResponse({"detail": "the invocation body must be a JSON envelope"}, status_code=400)
    if not isinstance(envelope, dict) or not isinstance(envelope.get("path"), str):
        return JSONResponse({"detail": 'envelope needs "path" (and "method", "json")'}, status_code=400)
    method, path = str(envelope.get("method") or "POST").upper(), envelope["path"]
    query = str(envelope.get("query") or "")
    if path.startswith("/__probe/"):
        if not PROBE_ENABLED:
            return JSONResponse({"detail": "probe operations are disabled (STUDIO_PROBE)"}, status_code=404)
        return await probe(path[len("/__probe/"):], dict(parse_qsl(query)), request, raw)
    if method not in ("GET", "POST") or not ALLOWED.match(path):
        return JSONResponse({"detail": f"{method} {path} is not a route of the hosted studio"}, status_code=404)

    headers = relay_headers(str(envelope.get("user") or ""), str(envelope.get("role") or ""))
    body: bytes | None = None
    try:
        if envelope.get("body_file"):       # a body too large for the gateway: the front put it into the session's files first
            f = safe_session_file(str(envelope["body_file"]))
            body = f.read_bytes()
            f.unlink(missing_ok=True)
            headers["content-type"] = "application/json"
        elif "json" in envelope:
            body = json.dumps(envelope["json"], ensure_ascii=False).encode("utf-8")
            headers["content-type"] = "application/json"
        await backend.ensure()
        upstream = await backend.client().request(method, f"{BACKEND}{path}" + (f"?{query}" if query else ""), data=body, headers=headers)
    except Exception as e:  # noqa: BLE001 - the caller gets the reason, never a bare 500
        log.exception("relay %s %s failed before the backend answered", method, path)
        return JSONResponse({"detail": f"hosted studio: {type(e).__name__}: {e}"}, status_code=502)

    async def stream() -> AsyncIterator[bytes]:
        try:
            async for chunk in upstream.content.iter_any():
                yield chunk
        finally:
            upstream.close()   # also on cancellation: closing the loopback connection cancels the backend's generator

    out = {k: upstream.headers[k] for k in PASS_RESPONSE_HEADERS if k in upstream.headers}
    out["x-studio-status"] = str(upstream.status)
    media = upstream.headers.get("content-type", "application/octet-stream")
    if "content-length" in upstream.headers and not media.startswith("text/event-stream"):
        out["content-length"] = upstream.headers["content-length"]
    return StreamingResponse(stream(), status_code=upstream.status, media_type=media, headers=out)


# ----------------------------------------------------------------------------------------------- Responses: one turn
def is_zh(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text))


async def backend_sse(path: str, body: dict[str, Any]) -> AsyncIterator[tuple[str, dict[str, Any]]]:
    """POST to a streaming route of the backend and yield (event, data). Events can be far longer than a line buffer
    (a `done` event carries the whole three.js page), so blocks are cut on the blank line, not read line by line."""
    await backend.ensure()
    headers = {**relay_headers("responses", "visitor"), "content-type": "application/json"}
    async with backend.client().post(f"{BACKEND}{path}", data=json.dumps(body, ensure_ascii=False).encode("utf-8"), headers=headers) as r:
        if r.status != 200:
            yield "error", {"message": f"HTTP {r.status}: {(await r.text())[:400]}"}
            return
        buf = bytearray()
        async for chunk in r.content.iter_any():
            buf.extend(chunk)
            while (i := buf.find(b"\n\n")) >= 0:
                block, event, data = bytes(buf[:i]).decode("utf-8", "replace"), "message", []
                del buf[:i + 2]
                for line in block.split("\n"):
                    if line.startswith("event:"):
                        event = line[6:].strip()
                    elif line.startswith("data:"):
                        data.append(line[5:].lstrip())
                if data:
                    try:
                        payload = json.loads("\n".join(data))
                    except ValueError:
                        payload = {"raw": "\n".join(data)}
                    yield event, payload if isinstance(payload, dict) else {"value": payload}


def model_label() -> str:
    """gpt-6.3-astra → GPT-6.3; the same rule as proposal.model_label and modelName in static/app.js."""
    m = re.match(r"gpt-(\d+(?:\.\d+)?)", os.getenv("AOAI_DEPLOYMENT", ""), re.IGNORECASE)
    return f"GPT-{m.group(1)}" if m else "GPT-6"


def metric_lines(metrics: Any) -> str:
    rows = [m for m in metrics or [] if isinstance(m, dict)]
    return "".join(f"- {m.get('label', '')}: {m.get('value', '')} {m.get('unit', '')}".rstrip()
                   + (f" ({m['note']})" if m.get("note") else "") + "\n" for m in rows)


async def studio_turn(text: str, cancelled: asyncio.Event) -> AsyncIterator[str]:
    """Text deltas of one turn: Track A (three.js page), then Track B (CadQuery -> STEP), then where the files are."""
    en = not is_zh(text)
    lang = "en" if en else "zh"
    if len(text) < 4:
        yield ("Describe the part to model, for example: an aluminium cold plate 320 x 180 x 12 mm with six S-shaped channels."
               if en else "请描述要建模的零件，例如：320 × 180 × 12 mm 的铝制水冷板，6 条 S 形流道。")
        return
    t0 = time.time()
    gpt = model_label()
    yield (f"Track A. {gpt} is writing the three.js model" if en else f"轨 A：{gpt} 正在写 three.js 模型")
    generation: dict[str, Any] | None = None
    async for event, data in backend_sse("/api/generate", {"messages": [{"role": "user", "content": text[:8000]}], "lang": lang,
                                                           "reasoning_effort": RESPONSES_EFFORT}):
        if cancelled.is_set():
            return
        if event == "heartbeat":
            yield "."
        elif event == "error":
            yield f"\n\n{'Generation failed' if en else '生成失败'}: {data.get('message')}\n"
            return
        elif event == "done":
            generation = data
    if not generation:
        yield "\n\n" + ("The model stream ended without a result." if en else "模型流结束但没有结果。") + "\n"
        return
    usage = generation.get("usage") or {}
    yield (f"\n\n**{'Summary' if en else '摘要'}** ({generation.get('latency_s')} s, {usage.get('completion_tokens')} "
           f"{'output tokens' if en else '输出 token'}, {generation.get('actual_model') or generation.get('model')})\n\n"
           f"{generation.get('summary', '')}\n\n**{'Figures printed by the model (its own estimates)' if en else '模型给出的指标（模型自己的估算）'}**\n\n"
           f"{metric_lines(generation.get('metrics'))}\n")

    yield (f"Track B. {gpt} is writing the CadQuery script; OpenCascade builds the STEP solid" if en
           else f"轨 B：{gpt} 正在写 CadQuery 脚本，OpenCascade 构建 STEP 实体")
    cad: dict[str, Any] | None = None
    async for event, data in backend_sse("/api/cad", {"prompt": text[:8000], "summary": str(generation.get("summary", ""))[:4000],
                                                      "html": str(generation.get("html", ""))[:400_000], "lang": lang,
                                                      "request_id": generation.get("request_id"), "reasoning_effort": RESPONSES_EFFORT}):
        if cancelled.is_set():
            return
        if event == "heartbeat":
            yield "."
        elif event == "attempt_failed":
            yield f"\n{'attempt' if en else '第'} {data.get('n')} {'failed, retrying' if en else '次未通过，重试'}"
        elif event == "error":
            yield f"\n\n{'STEP failed' if en else 'STEP 失败'}: {data.get('message')}\n"
        elif event == "done":
            cad = data

    out_dir = files_dir() / "studio" / (cad["job_id"] if cad else f"a-{generation.get('request_id', 'x')[:12]}")
    saved: list[str] = []
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "model.html").write_text(str(generation.get("html", "")), encoding="utf-8")
        saved.append("model.html")
        if cad:
            for name in ("model.step", "model.stl", "model.glb", "model.py", "parts.json"):
                src = APP_DIR / "cad_out" / cad["job_id"] / name
                if src.is_file():
                    shutil.copyfile(src, out_dir / name)
                    saved.append(name)
    except OSError as e:
        yield f"\n\n{'Could not save the files' if en else '文件保存失败'}: {type(e).__name__}: {e}\n"
    if cad:
        yield (f"\n\n**{'STEP solid, measured by OpenCascade on the exact B-rep' if en else 'STEP 实体（OpenCascade 在精确 B-rep 上计算）'}** "
               f"({cad.get('latency_s')} s, {cad.get('attempts')} {'attempt(s)' if en else '次尝试'})\n\n{metric_lines(cad.get('metrics'))}\n")
    rel = out_dir.relative_to(files_dir()).as_posix()
    yield (f"**{'Files in this session' if en else '本会话的文件'}** ({'path' if en else '路径'} `{rel}/`): "
           + ", ".join(f"`{n}` ({(out_dir / n).stat().st_size:,} B)" for n in saved if (out_dir / n).is_file())
           + ("\n\nDownload them with the Session Files API of this agent session. Total " if en else "\n\n用本 agent 会话的 Session Files API 下载。总耗时 ")
           + f"{time.time() - t0:.0f} s.\n")


@host.response_handler
async def respond(request: CreateResponse, context: ResponseContext, cancellation_signal: asyncio.Event):
    text = (await context.get_input_text() or "").strip()
    stream = ResponseEventStream(response_id=context.response_id, request=request)
    yield stream.emit_created()
    yield stream.emit_in_progress()
    message = stream.add_output_item_message()
    yield message.emit_added()
    part = message.add_text_content()
    yield part.emit_added()
    try:
        async for piece in studio_turn(text, cancellation_signal):
            yield part.emit_delta(piece)
    except Exception as e:  # noqa: BLE001 - the caller reads the reason in the answer
        log.exception("responses turn failed")
        yield part.emit_delta(f"\n\n{type(e).__name__}: {e}\n")
    yield part.emit_text_done()
    yield part.emit_done()
    yield message.emit_done()
    yield stream.emit_completed()


@host.shutdown_handler
async def on_shutdown() -> None:
    await backend.stop()


# ----------------------------------------------------------------------------------------------- probe operations
# Diagnostics for the migration study (STUDIO_PROBE=1): what the Foundry gateway passes, how large a body it carries,
# what the sandbox looks like, whether CadQuery builds a STEP here and which identity gets a token.
def facts() -> dict[str, Any]:
    def writable(p: str) -> bool:
        return os.path.isdir(p) and os.access(p, os.W_OK)

    def disk(p: str) -> dict[str, Any] | None:
        try:
            u = shutil.disk_usage(p)
            return {"total_gb": round(u.total / 2**30, 1), "free_gb": round(u.free / 2**30, 1)}
        except OSError:
            return None

    mem: dict[str, str] = {}
    try:
        for ln in Path("/proc/meminfo").read_text().splitlines()[:3]:
            k, v = ln.split(":", 1)
            mem[k] = v.strip()
    except OSError:
        pass
    home = str(Path.home())
    shown = ("FOUNDRY_AGENT_NAME", "FOUNDRY_AGENT_VERSION", "FOUNDRY_AGENT_SESSION_ID", "FOUNDRY_PROJECT_ENDPOINT", "PORT", "HOME",
             "AOAI_ENDPOINT", "AOAI_DEPLOYMENT", "AOAI_IMAGE_DEPLOYMENT", "MAI_ENDPOINT")
    prefixes = ("FOUNDRY_", "AGENT_", "AZURE_", "IDENTITY_", "MSI_", "APPLICATIONINSIGHTS_", "OTEL_", "SSE_", "WS_")
    return {
        "host": platform.node(), "python": sys.version.split()[0], "machine": platform.machine(), "cpus": os.cpu_count(), "mem": mem,
        "uid": os.getuid() if hasattr(os, "getuid") else None, "cwd": os.getcwd(), "home": home, "files_dir": str(files_dir()),
        "writable": {p: writable(p) for p in (str(APP_DIR), str(APP_DIR / "cad_out"), home, "/files", "/tmp")},
        "disk": {p: disk(p) for p in ("/", home, "/files")},
        "storage": STORAGE, "uptime_s": round(time.time() - BOOT, 1),
        "backend": {"pid": backend.proc.pid if backend.proc else None, "alive": bool(backend.proc and backend.proc.poll() is None),
                    "ready": backend.ready, "restarts": backend.restarts},
        "env": {k: os.environ[k] for k in shown if k in os.environ},
        "env_names": sorted(k for k in os.environ if k.startswith(prefixes)),
    }


def pattern(n: int) -> bytes:
    block = bytes(range(256)) * 256   # 64 KiB
    return (block * (n // len(block) + 1))[:n]


def run_reference_cad() -> dict[str, Any]:
    """The real runner (cad_runner.py) on the reference script the studio ships: STEP, STL and GLB plus exact metrics."""
    out = APP_DIR / "cad_out" / f"probe{int(time.time()) % 10**7:07d}"
    t = time.time()
    p = subprocess.run([sys.executable, str(APP_DIR / "cad_runner.py"), str(APP_DIR / "cad_examples" / "coldplate.py"), str(out), "--timeout", "240"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(APP_DIR), timeout=300)
    res: dict[str, Any] = {"exit": p.returncode, "seconds": round(time.time() - t, 1), "out_dir": str(out)}
    try:
        data = json.loads(p.stdout.strip().splitlines()[-1])
        res.update({k: data.get(k) for k in ("ok", "volume_mm3", "mass_kg", "bbox_mm", "solids", "faces", "elapsed_s", "step_bytes", "stl_bytes",
                                             "glb_bytes", "error")})
    except (ValueError, IndexError):
        res["stdout_tail"], res["stderr_tail"] = p.stdout[-600:], p.stderr[-1200:]
    step = out / "model.step"
    if step.is_file():
        res["step_header"] = step.read_bytes()[:12].decode("ascii", "replace")
        res["step_iso_10303_21"] = res["step_header"] == "ISO-10303-21"
        try:
            dest = files_dir() / "probe"
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(step, dest / "model.step")
            res["session_file"] = "probe/model.step"
            res["step_sha256"] = hashlib.sha256(step.read_bytes()).hexdigest()
        except OSError as e:
            res["session_file_error"] = f"{type(e).__name__}: {e}"
    return res


def token_claims(scope: str) -> dict[str, Any]:
    from azure.identity import DefaultAzureCredential

    t = time.time()
    try:
        tok = DefaultAzureCredential(exclude_interactive_browser_credential=True).get_token(scope)
    except Exception as e:  # noqa: BLE001 - the probe reports the reason
        return {"ok": False, "scope": scope, "seconds": round(time.time() - t, 1), "error": f"{type(e).__name__}: {str(e)[:900]}"}
    part = tok.token.split(".")[1]
    claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    return {"ok": True, "scope": scope, "seconds": round(time.time() - t, 1), "expires_in_s": int(tok.expires_on - time.time()),
            "claims": {k: claims.get(k) for k in ("aud", "appid", "azp", "oid", "sub", "idtyp", "tid", "xms_mirid", "xms_idrel", "roles")}}


async def probe(op: str, q: dict[str, str], request: Request, raw: bytes) -> Response:
    if op == "echo":
        show = ("content-type", "content-length", "user-agent", "accept", "host", "x-agent-session-id")
        return JSONResponse({"query_keys": sorted(request.query_params.keys()),
                             "headers": {k: (v if k.startswith("x-client-") or k in show else f"<{len(v)} chars>") for k, v in request.headers.items()},
                             "body_bytes": len(raw), "body_sha256": hashlib.sha256(raw).hexdigest(),
                             "session_id": getattr(request.state, "session_id", None)})
    if op == "status":
        code = int(q.get("code", "404"))
        return JSONResponse({"detail": "probe status", "code": code}, status_code=code,
                            headers={"x-studio-status": str(code), "x-studio-test": "1", "content-disposition": 'attachment; filename="probe.bin"'})
    if op == "blob":
        n = int(q.get("kib", "64")) * 1024
        data = pattern(n)

        async def chunks() -> AsyncIterator[bytes]:
            for i in range(0, n, 65536):
                yield data[i:i + 65536]

        headers = {"x-studio-sha256": hashlib.sha256(data).hexdigest()}
        if q.get("cl") == "1":
            headers["content-length"] = str(n)
        return StreamingResponse(chunks(), media_type=q.get("ct", "application/octet-stream"), headers=headers)
    if op == "sse":
        n = int(q.get("kib", "64")) * 1024

        async def events() -> AsyncIterator[bytes]:
            yield b'event: start\ndata: {"ok": true}\n\n'
            yield ("event: done\ndata: " + json.dumps({"bytes": n, "payload": "0123456789abcdef" * (n // 16)}) + "\n\n").encode()

        return StreamingResponse(events(), media_type="text/event-stream")
    if op == "env":
        return JSONResponse(facts())
    if op == "cad":
        try:
            return JSONResponse(await asyncio.to_thread(run_reference_cad))
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": f"{type(e).__name__}: {e}"})
    if op == "token":
        scope = {"cog": "https://cognitiveservices.azure.com/.default", "ai": "https://ai.azure.com/.default"}.get(q.get("scope", "cog"))
        return JSONResponse(await asyncio.to_thread(token_claims, scope) if scope else {"ok": False, "error": "scope must be cog or ai"})
    if op == "files":
        listing: dict[str, Any] = {}
        for root in dict.fromkeys(("/files", str(Path.home()), str(files_dir()), str(APP_DIR / "cad_out"))):
            try:
                listing[root] = sorted(p.name + ("/" if p.is_dir() else "") for p in Path(root).iterdir())[:60]
            except OSError as e:
                listing[root] = f"{type(e).__name__}: {e}"
        written: dict[str, str] = {}
        for label, target in (("files_dir", files_dir() / "probe" / "hello.txt"), ("home", Path.home() / "probe-home.txt")):
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(f"hello from the agent at {time.time():.0f}\n", encoding="utf-8")
                written[label] = str(target)
            except OSError as e:
                written[label] = f"{type(e).__name__}: {e}"
        return JSONResponse({"listing": listing, "written": written})
    return JSONResponse({"detail": f"unknown probe operation {op}"}, status_code=404)


def main() -> None:
    STORAGE.update(prepare_storage())
    log.info("storage: %s", STORAGE)
    backend.spawn()   # warms up while the agent host starts; ensure() waits for it on the first request
    host.run()


if __name__ == "__main__":
    main()
