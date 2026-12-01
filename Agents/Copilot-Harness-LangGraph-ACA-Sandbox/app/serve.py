"""One conversation with the harness behind a local HTTP endpoint inside the sandbox.

    python serve.py --foundry https://<resource>.openai.azure.com
    GET  http://127.0.0.1:8080/health    process ID, start time, turns served; it changes nothing
    POST http://127.0.0.1:8080/turn      body {"question": "..."}; answers with the record of that turn

One Copilot SDK session lives as long as this process, so every turn sees the earlier ones. The server listens on
127.0.0.1 only: tools/sbx.py reaches it through the sandbox data plane, and no port of the sandbox is opened.
When the sandbox is suspended the platform keeps this process in the memory snapshot, and the conversation goes on
after a resume. When the process ends the conversation is gone: the next start is a new session.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import harness

STARTED_WALL, STARTED_MONO = time.time(), time.monotonic()
STARTED_UTC = datetime.now(timezone.utc).isoformat(timespec="seconds")
STATE = {"loop": None, "harness": None, "timeout": 420.0}
ONE_TURN = threading.Lock()  # one session: one turn at a time; a second caller waits


def uptime() -> dict:
    h = STATE["harness"]
    return {"pid": os.getpid(), "process_started_utc": STARTED_UTC, "wall_uptime_seconds": round(time.time() - STARTED_WALL, 1),
            "monotonic_uptime_seconds": round(time.monotonic() - STARTED_MONO, 1), "turns_served": h.turns if h else 0}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, doc: dict) -> None:
        body = json.dumps(doc, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path.split("?")[0] != "/health":
            self._send(404, {"error": "GET /health or POST /turn"})
            return
        self._send(200, {"status": "ok", "busy": ONE_TURN.locked(), **uptime()})

    def do_POST(self) -> None:
        if self.path.split("?")[0] != "/turn":
            self._send(404, {"error": "GET /health or POST /turn"})
            return
        try:
            doc = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            question = doc.get("question") if isinstance(doc, dict) else None
            if not isinstance(question, str) or not question.strip():
                self._send(400, {"error": 'the body must be {"question": "..."}'})
                return
            with ONE_TURN:
                turn = asyncio.run_coroutine_threadsafe(STATE["harness"].turn(question), STATE["loop"]).result(timeout=STATE["timeout"] + 60)
            self._send(200, {**uptime(), **turn})
        except Exception as exc:  # the caller gets the reason; the service keeps running
            self._send(500, {"error": f"{type(exc).__name__}: {str(exc)[:600]}"})

    def log_message(self, *args) -> None:
        pass


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--foundry", required=True, help="https://<resource>.openai.azure.com")
    ap.add_argument("--harness-model", default="gpt-5.5")
    ap.add_argument("--agent-model", default="gpt-4.1-mini")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--timeout", type=float, default=420.0, help="seconds to wait for one turn")
    a = ap.parse_args()
    h = harness.Harness(a.foundry, workspace=harness.BASE / "ws_service", harness_model=a.harness_model, agent_model=a.agent_model,
                        timeout=a.timeout)
    await h.start()  # the SDK client and the session stay on this thread's event loop
    STATE.update(loop=asyncio.get_running_loop(), harness=h, timeout=a.timeout)
    server = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"SERVE=READY pid={os.getpid()} port={a.port} started_utc={STARTED_UTC}", flush=True)
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
