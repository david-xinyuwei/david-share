"""One small worker, run unchanged as a Foundry hosted agent and in an ACA sandbox.

Each step adds 1 to a counter in memory and one line to a file in $HOME, so a stop and start shows what survives.
Port 8088 is the hosted agent contract. Port 3000 is a status page for the port test.
"""
import datetime as dt
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from azure.ai.agentserver.invocations import InvocationAgentServerHost
from starlette.requests import Request
from starlette.responses import JSONResponse

PROGRESS = Path(os.environ.get("HOME", "/root")) / "progress.log"
STARTED = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
lock = threading.Lock()
steps_in_memory = 0


def status() -> dict:
    on_disk = len(PROGRESS.read_text().splitlines()) if PROGRESS.exists() else 0
    return {"steps_in_memory": steps_in_memory, "steps_on_disk": on_disk, "process_started": STARTED, "pid": os.getpid()}


def step(note: str) -> dict:
    global steps_in_memory
    with lock:
        steps_in_memory += 1
        line = f"{dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')} step {steps_in_memory} {note}"
        with PROGRESS.open("a") as f:
            f.write(line + "\n")
    print(line, flush=True)
    return status()


class StatusPage(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps(step("from port 3000") if self.path == "/step" else status()).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


app = InvocationAgentServerHost()


@app.invoke_handler
async def handle_invoke(request: Request):
    body = await request.body()
    note = (json.loads(body).get("note") if body else None) or "invoke"
    return JSONResponse(step(str(note)[:80]))


if __name__ == "__main__":
    threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", 3000), StatusPage).serve_forever, daemon=True).start()
    app.run()
