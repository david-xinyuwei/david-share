"""Probe agent for hosted-agent cold start, memory-snapshot restore and session-state checks.

Input text commands: "write:<token>" stores <token> in $HOME/state.txt and in process memory;
"read" reports both; anything else is echoed. Every reply is one JSON object.
"""
import asyncio
import json
import os
import secrets
import socket
import time
from pathlib import Path

from azure.ai.agentserver.responses import (
    CreateResponse,
    ResponseContext,
    ResponsesAgentServerHost,
    TextResponse,
)

# Set before app.run(): a sandbox restored from a memory snapshot inherits these values.
STARTUP_NONCE = secrets.token_hex(8)
STARTUP_WALL = time.time()
FAIL_AFTER_RESTORE = os.environ.get("FAIL_AFTER_RESTORE") == "1"
MEMORY = {"token": None, "writes": 0, "restored_at": None, "restores": 0}
STATE_FILE = Path.home() / "state.txt"

app = ResponsesAgentServerHost()


@app.after_restore_handler
async def after_restore(_context):
    if FAIL_AFTER_RESTORE:
        raise RuntimeError("after-restore hook fails on purpose (test of session_restore_failed)")
    MEMORY["restored_at"] = time.time()
    MEMORY["restores"] += 1


def _proc_uptime():
    try:
        with open("/proc/uptime") as f:
            return float(f.read().split()[0])
    except OSError:
        return None


@app.response_handler
async def handler(request: CreateResponse, context: ResponseContext, cancellation_signal: asyncio.Event):
    text = (await context.get_input_text() or "").strip()
    if text.startswith("write:"):
        token = text[len("write:"):]
        STATE_FILE.write_text(token, encoding="utf-8")
        MEMORY["token"] = token
        MEMORY["writes"] += 1
    file_token = STATE_FILE.read_text(encoding="utf-8") if STATE_FILE.exists() else None
    info = {
        "echo": text,
        "file_token": file_token,
        "memory_token": MEMORY["token"],
        "memory_writes": MEMORY["writes"],
        "restored_at": MEMORY["restored_at"],
        "restores": MEMORY["restores"],
        "startup_nonce": STARTUP_NONCE,
        "startup_wall": STARTUP_WALL,
        "handler_wall": time.time(),
        "proc_uptime_s": _proc_uptime(),
        "pid": os.getpid(),
        "host": socket.gethostname(),
        "home": str(Path.home()),
        "request_nonce": secrets.token_hex(4),
    }
    return TextResponse(context, request, text=json.dumps(info))


app.run()
