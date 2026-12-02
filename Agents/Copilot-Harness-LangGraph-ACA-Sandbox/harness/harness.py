"""The Microsoft Copilot harness in the LangGraph agent's process, with an isolated sandbox for its shell.

The Microsoft Copilot SDK starts the Copilot runtime inside this Python process; the runtime is the harness: it plans
each turn, calls the model, calls tools, keeps the conversation and compacts it when it grows. In-process hosting is
not a sandbox, so the harness gets none of the runtime's built-in tools here. It gets one tool, bash, which replaces
the built-in shell of that name: every command goes to the shell function the caller passes. tools/sbx.py passes one
that runs the command in an Azure Container Apps sandbox through the sandbox data plane; another isolation
environment needs only another function with the same signature.

Set here:
- Client mode "empty": no built-in tool, no instruction file, no telemetry and no GitHub sign-in unless a caller asks
  for them. The runtime keeps its sessions in <state_dir>/copilot, so a later process can resume a conversation.
- Model: deployments of your Microsoft Foundry resource through the SDK's bring-your-own-key provider, with a Microsoft
  Entra token of the credential the caller passes. No key is stored, and GitHub-hosted models are off.
- Permissions: every bash command goes through policy.py before it is sent to the sandbox.
"""
from __future__ import annotations

import asyncio
import dataclasses
import importlib.metadata
import json
import os
import platform
import sys
import sysconfig
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

if sys.platform == "win32" and sysconfig.get_platform() == "win-amd64" and platform.machine() == "ARM64":
    # x64 Python on Windows on Arm: the SDK would load the arm64 runtime, which this interpreter cannot load (WinError 193)
    platform.machine = lambda: "AMD64"

from copilot import CopilotClient, PermissionNoResult, RuntimeConnection, define_tool  # noqa: E402
from copilot.rpc import PermissionDecisionApproveOnce, PermissionDecisionReject  # noqa: E402
from copilot.session_events import (  # noqa: E402
    AssistantMessageData,
    AssistantUsageData,
    PermissionRequestCustomTool,
    PermissionRequestMcp,
    PermissionRequestRead,
    PermissionRequestUrl,
    SessionErrorData,
    ToolExecutionCompleteData,
    ToolExecutionStartData,
)
from pydantic import BaseModel, Field  # noqa: E402

import policy  # noqa: E402

AI_SCOPE = "https://ai.azure.com/.default"
PROVIDER = "foundry"
INSTRUCTIONS = """You work for an orchestrating agent that sends you tasks.
- Do shell and file work only with your bash tool. Its commands run in an isolated Linux sandbox, in your workspace folder.
- Use only the values the task gives you. You have no web access: never look up or estimate rates, prices or other data.
Answer in the language of the task."""
BASH_DESCRIPTION = ("Run a bash command in your workspace folder, which is in an isolated Linux sandbox. Each call is a new shell. "
                    "Returns the exit code and the output.")
REFUSED = ("Not allowed here. Allowed: shell commands that stay in the workspace folder, name no web address and do not delete, "
           "download or install.")
# events kept in the record of a turn, besides tool calls, model calls and messages
KEEP = ("subagent.", "session.compaction", "session.model_change", "assistant.turn_retry", "model.call_failure", "session.error",
        "session.session_limits", "session_limits_exhausted", "session.warning")


class BashParams(BaseModel):
    command: str = Field(description="The bash command. It runs in your workspace folder.")


def trim(value, limit: int = 3000):
    if isinstance(value, str):
        return value if len(value) <= limit else value[:limit] + f"...[{len(value)} chars]"
    if isinstance(value, dict):
        return {k: trim(v, limit) for k, v in value.items() if v is not None}
    if isinstance(value, (list, tuple)):
        return [trim(v, limit) for v in value]
    return value


def as_dict(data) -> dict:
    try:
        return trim(dataclasses.asdict(data)) if dataclasses.is_dataclass(data) else {"repr": trim(repr(data))}
    except Exception as exc:  # an event the SDK cannot turn into a dict is still recorded by name
        return {"unserializable": type(exc).__name__}


def text_of(result) -> str:
    """Text a tool returned, from the SDK's ToolExecutionCompleteResult."""
    if result is None:
        return ""
    parts = [getattr(result, "content", None), getattr(result, "detailed_content", None)]
    for item in getattr(result, "contents", None) or []:
        parts.append(getattr(item, "text", None))
    return "\n".join(dict.fromkeys(p for p in parts if isinstance(p, str)))  # the fields often repeat the same text


def model_entry(deployment: str, **limits) -> dict:
    """A model of the Foundry provider: the selection ID is foundry/<deployment>; limits such as max_prompt_tokens are optional."""
    return {"id": deployment, "provider": PROVIDER, "wire_model": deployment, **limits}


class Harness:
    """One Copilot SDK client with one session, on an event loop of its own, so that synchronous code such as the
    LangGraph agent's tools can call it. ask() is what the tool ask_harness calls; turn() returns the full record.

    shell(command) runs one command in the sandbox's workspace folder and returns {"exit_code", "stdout", "stderr"};
    it raises when the command could not be run.
    """

    def __init__(self, foundry: str, model: str, shell: Callable[[str], dict], state_dir: Path | str, credential, *,
                 workspace: str = "", session_id: str | None = None, resume: bool = False, approve_all: bool = False,
                 models: list[dict] | None = None, instructions: str = INSTRUCTIONS, available_tools: list[str] | None = None,
                 session_options: dict | None = None, client_options: dict | None = None, hooks: dict | None = None,
                 mcp_servers: tuple[str, ...] = (), url_hosts: tuple[str, ...] = (), read_roots: tuple[str, ...] = (),
                 timeout: float = 420.0):
        self.foundry, self.model, self.shell, self.credential = foundry.rstrip("/"), model, shell, credential
        self.state_dir, self.workspace = Path(state_dir), workspace
        self.session_id, self.resume, self.approve_all = session_id, resume, approve_all
        self.models = models or [model_entry(model)]
        self.instructions, self.available_tools = instructions, list(available_tools or [])
        self.session_options, self.client_options, self.hooks = dict(session_options or {}), dict(client_options or {}), hooks
        self.mcp_servers, self.url_hosts = set(mcp_servers), set(url_hosts)
        self.read_roots = [os.path.normcase(os.path.abspath(r)) for r in read_roots]
        self.timeout = timeout
        self.home, self.cwd = self.state_dir / "copilot", self.state_dir / "harness-cwd"
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, name="copilot-harness", daemon=True).start()
        self.client = self.session = None
        self.turns, self.info, self.records, self.execs, self.all_events = 0, {}, [], [], []
        self.prompt_size, self.runtime_shell, self.idle_times = {}, [], []
        self.t_origin = time.time()
        self._reset()

    # ------------------------------------------------------------------ lifecycle
    def run(self, coro, timeout: float | None = None):
        """Run a coroutine on the harness's event loop and wait for its result."""
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)

    def _options(self) -> dict:
        async def bearer(_args) -> str:
            return await asyncio.to_thread(lambda: self.credential.get_token(AI_SCOPE).token)

        opts = dict(
            model=f"{PROVIDER}/{self.model}",
            working_directory=str(self.cwd),
            system_message={"mode": "append", "content": self.instructions},
            permissions={"on_request": self._on_permission},
            instructions={"skip_custom_instructions": True},  # no instruction files from this machine
            github={"capi": {"enabled": False}},  # no GitHub-hosted models: every model call goes to the Foundry resource
            inference={"default_provider": PROVIDER, "models": self.models,
                       "providers": [{"name": PROVIDER, "type": "openai", "base_url": self.foundry + "/openai/v1/",
                                      "wire_api": "responses", "bearer_token_provider": bearer}]},
            tools={"definitions": [self._bash_tool()], "available_tools": ["custom:bash", *self.available_tools]},
        )
        if self.hooks:
            opts["hooks"] = {"handlers": self.hooks}
        for key, value in self.session_options.items():
            opts[key] = {**opts[key], **value} if isinstance(opts.get(key), dict) and isinstance(value, dict) else value
        return opts

    async def _start(self) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        self.cwd.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        await asyncio.to_thread(self.credential.get_token, AI_SCOPE)  # the first token takes the longest: before the first turn
        token_seconds = time.time() - t0
        t0 = time.time()
        self.client = CopilotClient(mode="empty", runtime=RuntimeConnection.for_inprocess(base_directory=str(self.home)), **self.client_options)
        await self.client.__aenter__()
        opts = self._options()
        if self.resume and self.session_id:
            self.session = await self.client.resume_session(self.session_id, **opts)
        else:
            self.session = await self.client.create_session(**({"session_id": self.session_id} if self.session_id else {}), **opts)
        self.session.on(self._on_event)
        self.info = {"sdk": importlib.metadata.version("microsoft-copilot-sdk"), "client_mode": "empty", "runtime": "in-process",
                     "pid": os.getpid(), "session_id": self.session.session_id, "resumed": bool(self.resume and self.session_id),
                     "model": self.model, "foundry": self.foundry, "workspace": self.workspace,
                     "permission_rules": "approve-all" if self.approve_all else "harness/policy.py",
                     "available_tools": ["custom:bash", *self.available_tools],
                     "host": {"platform": platform.platform(), "machine": platform.machine(), "python": sys.version.split()[0]},
                     "token_seconds": round(token_seconds, 2), "session_ready_seconds": round(time.time() - t0, 2)}

    def start(self) -> "Harness":
        self.run(self._start())
        return self

    async def _close(self) -> None:
        if self.session is not None:
            await self.session.disconnect()
        if self.client is not None:
            await self.client.__aexit__(None, None, None)

    def close(self) -> None:
        try:
            self.run(self._close(), timeout=120)
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)

    def __enter__(self) -> "Harness":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.close()

    # ------------------------------------------------------------------ the bash tool and the sandbox
    def run_shell(self, command: str) -> dict:
        """One command through the shell function, recorded with its times; an error is recorded and raised again."""
        row = {"utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "command": command, "t0": time.perf_counter()}
        try:
            result = self.shell(command)
        except Exception as exc:
            row.update(t1=time.perf_counter(), w1=time.time(), exit_code=None, stdout="", stderr="",
                       error=f"{type(exc).__name__}: {trim(str(exc), 400)}")
            row["seconds"] = round(row["t1"] - row["t0"], 2)
            self.execs.append(row)
            raise
        row.update(result, t1=time.perf_counter(), w1=time.time())
        row["seconds"] = round(row["t1"] - row["t0"], 2)
        self.execs.append(row)
        return row

    def _bash_tool(self):
        harness = self

        @define_tool(name="bash", overrides_built_in_tool=True, description=BASH_DESCRIPTION)
        async def bash(params: BashParams) -> str:
            row = await asyncio.to_thread(harness.run_shell, params.command)
            text = f"exit code {row['exit_code']}\n{row.get('stdout') or ''}"
            if row.get("stderr"):
                text += f"\nstderr:\n{row['stderr']}"
            return text[:20000]

        return bash

    # ------------------------------------------------------------------ permission requests and events
    def _on_permission(self, request, _invocation):
        if getattr(request, "managed_approval_required", False) is True:
            return PermissionNoResult()
        row: dict[str, Any] = {"kind": type(request).__name__.replace("PermissionRequest", "").lower()}
        if isinstance(request, PermissionRequestCustomTool):
            args = request.args
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    args = {}
            command = args.get("command") if isinstance(args, dict) else None
            row.update(tool=request.tool_name, command=trim(command or "", 300))
            if request.tool_name == "bash":
                ok = self.approve_all or (bool(command) and policy.allowed(policy.shell_request(command, self.workspace), self.workspace))
                row["rule"] = "approve-all" if self.approve_all else "policy.py"
            else:
                ok = policy.allowed({"kind": "customtool", "tool": request.tool_name}, self.workspace)
                row["rule"] = "policy.TOOLS"
        elif isinstance(request, PermissionRequestMcp):
            ok = request.server_name in self.mcp_servers
            row.update(server=request.server_name, tool=request.tool_name, rule="allowed MCP servers")
        elif isinstance(request, PermissionRequestUrl):
            ok = (urlparse(request.url).hostname or "") in self.url_hosts
            row.update(url=request.url, rule="allowed web hosts")
        elif isinstance(request, PermissionRequestRead):
            path = os.path.normcase(os.path.abspath(str(request.resolved_path or request.path or "")))
            ok = any(path == r or path.startswith(r + os.sep) for r in self.read_roots)
            row.update(path=str(request.resolved_path or request.path or ""), rule="allowed read folders")
        else:
            ok, row["rule"] = False, "refused: not a request this application approves"
        row["decision"] = "approve" if ok else "reject"
        self._permissions.append(row)
        return PermissionDecisionApproveOnce() if ok else PermissionDecisionReject(feedback=REFUSED)

    def _on_event(self, event) -> None:
        kind, now, agent = getattr(event.type, "value", str(event.type)), time.time(), getattr(event, "agent_id", None)
        if kind == "session.usage_info" and not self.prompt_size:
            self.prompt_size.update(as_dict(event.data))  # system prompt and tool definition tokens before the first model call
        if kind == "sandbox.decision":  # would mean the runtime ran a shell of its own on this machine
            self.runtime_shell.append({k: str(v) for k, v in as_dict(event.data).items()})
        if kind == "session.idle" and not agent:
            self.idle_times.append(now)
        if kind.startswith(KEEP):
            row = {"t": round(now - self._t0, 2), "kind": kind, "agent": agent, "data": trim(as_dict(event.data), 400)}
            self._events.append(row)
            self.all_events.append({**row, "t_session": round(now - self.t_origin, 2)})
        match event.data:
            case ToolExecutionStartData() as d:
                self._tools[d.tool_call_id] = {"name": d.tool_name, "agent": agent, "arguments": trim(d.arguments, 600), "start": now,
                                               "mcp_server": d.mcp_server_name}
            case ToolExecutionCompleteData() as d:
                row = self._tools.setdefault(d.tool_call_id, {"name": "?", "agent": agent, "start": now})
                row.update(success=d.success, seconds=round(now - row["start"], 2), result=trim(text_of(d.result), 1500),
                           error=getattr(d.error, "message", None))
            case AssistantUsageData() as d:
                took = getattr(d, "duration", None)  # the SDK reports a timedelta
                self._usage.append({"model": d.model, "agent": agent, "input": d.input_tokens or 0, "output": d.output_tokens or 0,
                                    "cache_read": d.cache_read_tokens or 0, "is_byok": d.is_byok, "cost": d.cost,
                                    "ai_credits_status": str(d.ai_credits_status) if d.ai_credits_status else None,
                                    "ms": round(took.total_seconds() * 1000) if hasattr(took, "total_seconds") else took})
            case AssistantMessageData() as d if d.content and not agent:
                self._messages.append({"t": round(now - self._t0, 2), "content": d.content})
            case SessionErrorData() as d:
                self._errors.append(f"{d.error_type}: {d.message} (status {d.status_code})")

    # ------------------------------------------------------------------ turns
    def _reset(self) -> None:
        self._tools, self._usage, self._permissions, self._errors, self._events, self._messages = {}, [], [], [], [], []
        self._t0 = time.time()

    def record(self, task: str, first_exec: int, sent: float) -> dict:
        usage = self._usage
        return {"turn": self.turns, "pid": os.getpid(), "session_id": self.session.session_id, "task": task,
                "answer": self._messages[-1]["content"] if self._messages else "", "messages": list(self._messages),
                "errors": list(self._errors), "turn_seconds": round(time.time() - sent, 2),
                "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "tool_calls": [{k: v for k, v in row.items() if k != "start"} for row in self._tools.values()],
                "sandbox_execs": [{k: v for k, v in e.items() if k not in ("t0", "t1", "w1")} for e in self.execs[first_exec:]],
                "usage": {"model_calls": len(usage), "input_tokens": sum(u["input"] for u in usage),
                          "output_tokens": sum(u["output"] for u in usage), "cache_read_tokens": sum(u["cache_read"] for u in usage),
                          "per_call": list(usage)},
                "permissions": list(self._permissions), "events": list(self._events),
                "prompt_tokens_at_start": {k: self.prompt_size.get(k) for k in ("system_tokens", "tool_definitions_tokens", "conversation_tokens", "token_limit")},
                "runtime_shell_events": list(self.runtime_shell)}

    async def _turn(self, task: str) -> dict:
        self._reset()
        first, sent = len(self.execs), time.time()
        try:
            await self.session.send_and_wait(task, timeout=self.timeout)
        except Exception as exc:  # a timeout or a failed model call belongs in the record of the turn
            self._errors.append(f"{type(exc).__name__}: {trim(str(exc), 400)}")
        self.turns += 1
        return self.record(task, first, sent)

    def turn(self, task: str) -> dict:
        rec = self.run(self._turn(task))
        self.records.append(rec)
        return rec

    def ask(self, task: str) -> str:
        """One turn; the harness's answer, or what went wrong. The LangGraph agent's tool ask_harness calls this."""
        rec = self.turn(task)
        if rec["errors"]:
            return f"The harness reported an error: {'; '.join(rec['errors'])}" + (f"\nIts answer: {rec['answer']}" if rec["answer"] else "")
        return rec["answer"] or ""

    def set_model(self, deployment: str) -> None:
        """Use another model deployment of the Foundry provider from the next turn on; it must be in models."""
        self.run(self.session.set_model(f"{PROVIDER}/{deployment}"))
        self.model = deployment


if __name__ == "__main__":
    # python harness/harness.py download-runtime --in-process: the SDK's own command (python -m copilot ...), run with the
    # platform fix above so that it fetches the runtime this interpreter can load. infra/up.ps1 runs it in step 2.
    import runpy

    sys.argv = ["copilot", *sys.argv[1:]]
    runpy.run_module("copilot", run_name="__main__", alter_sys=True)
