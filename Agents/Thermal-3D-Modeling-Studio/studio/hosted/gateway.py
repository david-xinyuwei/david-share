"""Web front of the hosted-agent edition.

The Foundry hosted agent's endpoint accepts Microsoft Entra tokens only and forwards no cookie, so a browser cannot
open it directly. This front is the studio's own app.py in front of that endpoint:

  served here, unchanged      sign-in (cookie), the page and its scripts, the saved examples (cache/, cad_cache/, render_cache/)
  sent to the hosted agent    every live route: generation, self-check, STEP, renders, concept image, proposal, STEP file download

A live request is wrapped in a JSON envelope and posted to the agent's Invocations endpoint with this app's managed
identity; the agent's answer (SSE, JSON or a file) is streamed back to the browser as it arrives. One agent session
per signed-in browser session: each visitor's model-written CadQuery runs in its own sandbox.

Environment:
  STUDIO_AGENT_ENDPOINT   https://<resource>.services.ai.azure.com/api/projects/<project>/agents/<agent>   (Entra token)
  STUDIO_AGENT_DIRECT     http://127.0.0.1:8088/invocations   (local test against agent_main.py, no token)
  STUDIO_BODY_FILE_BYTES  a larger JSON body goes through the Session Files API first (0 = always inline)
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import time
from typing import Any, AsyncIterator
from uuid import uuid4

import aiohttp
from fastapi import Request
from fastapi.responses import JSONResponse, StreamingResponse

log = logging.getLogger("studio.gateway")

AGENT_ENDPOINT = os.getenv("STUDIO_AGENT_ENDPOINT", "").strip().rstrip("/")
AGENT_DIRECT = os.getenv("STUDIO_AGENT_DIRECT", "").strip()
BODY_FILE_BYTES = int(os.getenv("STUDIO_BODY_FILE_BYTES", "0"))
SCOPE = "https://ai.azure.com/.default"
LIVE_POST = {"/api/generate", "/api/selfcheck", "/api/cad", "/api/render", "/api/render/mai", "/api/concept", "/api/proposal",
             "/api/connection/test"}
CAD_FILE = re.compile(r"^/api/cad/file/[0-9a-f]{12}/[A-Za-z0-9_.]{1,40}$")   # live jobs only; cache-<id> jobs are served here
PASS_RESPONSE_HEADERS = ("content-disposition", "cache-control", "x-proposal-narrative", "x-proposal-tokens", "content-length")


class AgentToken:
    """Entra token for the Foundry data plane, cached until shortly before it expires."""

    def __init__(self, studio: Any) -> None:
        from azure.identity import ChainedTokenCredential, DefaultAzureCredential

        # Container Apps: the app's managed identity. A workstation: Azure CLI, with app.py's az.cmd fallback for Windows.
        self._cred = ChainedTokenCredential(DefaultAzureCredential(exclude_interactive_browser_credential=True), studio.AzCommandCredential())
        self._token, self._expires, self._lock = None, 0.0, asyncio.Lock()

    async def get(self, force: bool = False) -> str:
        async with self._lock:
            if force or not self._token or time.time() > self._expires - 300:
                tok = await asyncio.to_thread(self._cred.get_token, SCOPE)
                self._token, self._expires = tok.token, float(tok.expires_on)
            return self._token


def agent_session_id(cookie: str) -> str:
    """One agent session per signed-in browser session; 44 characters from the allowed set (8-128, letters, digits, - and _)."""
    return "t3d-" + hashlib.sha256(cookie.encode("utf-8")).hexdigest()[:40]


def install(studio: Any) -> None:
    """Add the gateway in front of app.py's routes. `studio` is the imported app module."""
    if not (AGENT_ENDPOINT or AGENT_DIRECT):
        raise RuntimeError("set STUDIO_AGENT_ENDPOINT (Foundry hosted agent) or STUDIO_AGENT_DIRECT (local agent_main.py)")
    token = AgentToken(studio) if AGENT_ENDPOINT else None
    state: dict[str, Any] = {"http": None, "calls": 0, "last_error": None}

    def http() -> aiohttp.ClientSession:
        if state["http"] is None or state["http"].closed:
            state["http"] = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, sock_connect=30, sock_read=900))
        return state["http"]

    def invocations_url(sid: str) -> str:
        if AGENT_DIRECT:
            return f"{AGENT_DIRECT}?agent_session_id={sid}"
        return f"{AGENT_ENDPOINT}/endpoint/protocols/invocations?api-version=v1&agent_session_id={sid}"

    async def auth(force: bool = False) -> dict[str, str]:
        return {"Authorization": f"Bearer {await token.get(force)}"} if token else {}

    async def put_body_file(sid: str, data: bytes) -> str:
        """Body too large to send inline: store it in the session's files and pass its path in the envelope."""
        name = f"inbox/{uuid4().hex}.json"
        url = f"{AGENT_ENDPOINT}/endpoint/sessions/{sid}/files/content?api-version=v1&path={name}"
        async with http().put(url, data=data, headers={**await auth(), "Content-Type": "application/octet-stream"}) as r:
            if r.status >= 300:
                raise RuntimeError(f"session file upload failed: HTTP {r.status}: {(await r.text())[:300]}")
        return name

    async def call_agent(envelope: dict[str, Any], sid: str, raw: bytes | None, parsed: Any) -> StreamingResponse | JSONResponse:
        state["calls"] += 1
        t0 = time.time()
        try:
            if raw and AGENT_ENDPOINT and BODY_FILE_BYTES and len(raw) > BODY_FILE_BYTES:
                envelope["body_file"] = await put_body_file(sid, raw)
            elif raw is not None:
                envelope["json"] = parsed
            payload = json.dumps(envelope, ensure_ascii=False).encode("utf-8")
            upstream, refresh = None, False
            for attempt in (1, 2, 3):
                upstream = await http().post(invocations_url(sid), data=payload,
                                             headers={**await auth(refresh), "Content-Type": "application/json", "Accept": "*/*"})
                if "x-studio-status" in upstream.headers or attempt == 3:
                    break                      # the studio inside the agent answered (whatever its status), or we give up
                if upstream.status == 401 and not refresh:
                    refresh = True             # an expired token: fetch a new one and send the request once more
                elif upstream.status in (424, 503):
                    await asyncio.sleep(2 * attempt)   # the session's sandbox is still starting: the request was not handled yet
                else:
                    break
                upstream.close()
        except Exception as e:  # noqa: BLE001 - the browser shows the reason
            state["last_error"] = f"{type(e).__name__}: {e}"
            log.exception("agent call failed path=%s", envelope.get("path"))
            return JSONResponse({"detail": f"Hosted agent unreachable: {type(e).__name__}: {e}"}, status_code=502)

        app_status = upstream.headers.get("x-studio-status")
        if app_status is None and upstream.status >= 400:
            # The answer came from the Foundry gateway, not from the studio inside the agent.
            text = (await upstream.text())[:600]
            upstream.close()
            state["last_error"] = f"HTTP {upstream.status}: {text}"
            log.warning("agent gateway error path=%s status=%s after %.1fs: %s", envelope.get("path"), upstream.status, time.time() - t0, text)
            return JSONResponse({"detail": f"Hosted agent error (HTTP {upstream.status}): {text}"}, status_code=502)

        async def stream() -> AsyncIterator[bytes]:
            try:
                async for chunk in upstream.content.iter_any():
                    yield chunk
            finally:
                upstream.close()

        media = upstream.headers.get("content-type", "application/octet-stream")
        headers = {k: upstream.headers[k] for k in PASS_RESPONSE_HEADERS if k in upstream.headers}
        if media.startswith("text/event-stream"):
            headers.pop("content-length", None)
            headers.update({"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
        return StreamingResponse(stream(), status_code=int(app_status or upstream.status), media_type=media, headers=headers)

    @studio.app.middleware("http")
    async def gateway(request: Request, call_next):
        path, method = request.url.path, request.method
        if not ((method == "POST" and path in LIVE_POST) or (method == "GET" and CAD_FILE.match(path))):
            return await call_next(request)
        cookie = request.cookies.get(studio.COOKIE)
        session = studio.read_session(cookie)
        if not session:
            return JSONResponse({"detail": "not signed in"}, status_code=401)
        raw = await request.body() if method == "POST" else None
        parsed = None
        if raw:
            try:
                parsed = json.loads(raw)
            except ValueError:
                return JSONResponse({"detail": "request body is not valid JSON"}, status_code=422)
        envelope = {"method": method, "path": path, "query": request.url.query, "user": session[0], "role": session[1]}
        return await call_agent(envelope, agent_session_id(cookie), raw, parsed)

    @studio.app.get("/api/agent")
    async def agent_info(request: Request):
        """Which hosted agent serves the live routes (shown by verify scripts; no secret in it)."""
        studio.require_user(request)
        return {"mode": "foundry-hosted-agent" if AGENT_ENDPOINT else "direct", "agent_endpoint": AGENT_ENDPOINT or AGENT_DIRECT,
                "session_id": agent_session_id(request.cookies.get(studio.COOKIE) or ""), "calls": state["calls"],
                "last_error": state["last_error"], "body_file_bytes": BODY_FILE_BYTES}

    log.info("live routes go to %s", AGENT_ENDPOINT or AGENT_DIRECT)
