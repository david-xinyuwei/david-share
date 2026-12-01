"""The Microsoft Copilot harness in this process, with the LangGraph agent FX Desk as an in-process tool.

The Microsoft Copilot SDK starts the Copilot runtime inside this Python process; the runtime is the harness: it plans
the turn, calls the model, and owns the built-in file and shell tools. Three things are set here:

- Model: a deployment of your Microsoft Foundry resource, through the SDK's bring-your-own-key provider with a
  Microsoft Entra token of the sandbox group's managed identity. No key is stored and GitHub-hosted models are off.
- LangGraph: the graph in graph.py is registered as the tool ask_fx_desk. A call is a Python function call inside
  this process; there is no endpoint, connection or key between the two agents.
- Permissions: the harness's file and shell tools act on the machine that runs this process, so every request goes
  through policy.py: only ask_fx_desk, files inside the session's workspace folder and shell commands that stay there.

run_once.py (one question, then exit) and serve.py (one conversation behind a local HTTP endpoint) both use this
module, so both run the same session settings.
"""
from __future__ import annotations

import asyncio
import dataclasses
import importlib.metadata
import logging
import platform
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from azure.identity import ManagedIdentityCredential
from copilot import CopilotClient, PermissionNoResult, RuntimeConnection, define_tool
from copilot.rpc import PermissionDecisionApproveOnce, PermissionDecisionReject
from copilot.session_events import (
    AssistantMessageData,
    AssistantUsageData,
    PermissionRequestCustomTool,
    PermissionRequestRead,
    PermissionRequestShell,
    PermissionRequestWrite,
    SessionErrorData,
    ToolExecutionCompleteData,
    ToolExecutionStartData,
)
from langchain_openai import AzureChatOpenAI
from pydantic import BaseModel, Field

import graph as fxdesk
import policy

BASE = Path("/root/harness")
RUNTIME_HOME = BASE / "copilot"  # the runtime's own state and configuration; one folder for every start, so nothing loads from ~/.copilot

INSTRUCTIONS = """You are a deal desk assistant.
- For any exchange rate or currency conversion, call the FX Desk agent through the ask_fx_desk tool. Never estimate or recall rates yourself.
- Quote the rate date and the source exactly as FX Desk returns them.
- When asked for a file, write it in the workspace with your file or shell tools and show its content.
Answer in the language of the user."""


class AskFxDesk(BaseModel):
    """Arguments of the ask_fx_desk tool. Module level: the SDK resolves the tool's annotations from module globals."""

    question: str = Field(description="The currency question in plain language, with amounts, currency codes and any date.")


class Token:
    """Microsoft Entra token of the managed identity for one scope, cached until five minutes before it expires."""

    def __init__(self, scope: str):
        self.scope, self.token, self.credential = scope, None, ManagedIdentityCredential()

    def get(self) -> str:
        if self.token is None or self.token.expires_on - time.time() < 300:
            self.token = self.credential.get_token(self.scope)
        return self.token.token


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


def describe(request) -> dict:
    """A permission request of the SDK as the plain dictionary policy.allowed() reads."""
    kind = type(request).__name__.replace("PermissionRequest", "").lower()
    match request:
        case PermissionRequestCustomTool(tool_name=name):
            return {"kind": kind, "tool": name, "detail": name}
        case PermissionRequestWrite(file_name=name, resolved_path=path):
            return {"kind": kind, "path": path or name, "detail": path or name}
        case PermissionRequestRead(path=name, resolved_path=path):
            return {"kind": kind, "path": path or name, "detail": path or name}
        case PermissionRequestShell(full_command_text=command):
            return {"kind": kind, "command": command, "cwd": request.resolved_working_directory,
                    "paths": [*(request.resolved_paths or []), *(request.possible_paths or [])],
                    "urls": list(request.possible_urls or []), "detail": command}
    # any other kind, for example the url request the runtime raises for a command that names a web address
    return {"kind": kind, "detail": str(getattr(request, "url", None) or getattr(request, "intention", None) or "")}


def runtime() -> RuntimeConnection:
    RUNTIME_HOME.mkdir(parents=True, exist_ok=True)
    return RuntimeConnection.for_inprocess(base_directory=str(RUNTIME_HOME))


async def ping() -> str:
    """Start the Copilot runtime in this process and ping it. The first start downloads the runtime."""
    async with CopilotClient(mode="coding-agent", runtime=runtime()) as client:
        return (await client.ping("hello")).message


class Harness:
    """One Copilot SDK client with one session. turn() sends a question and returns the record of that turn."""

    def __init__(self, foundry: str, *, workspace: Path, harness_model: str = "gpt-5.5", agent_model: str = "gpt-4.1-mini",
                 approve_all: bool = False, timeout: float = 420.0):
        self.foundry, self.workspace = foundry.rstrip("/"), Path(workspace)
        self.harness_model, self.agent_model = harness_model, agent_model
        self.approve_all, self.timeout = approve_all, timeout
        self.thread_id = str(uuid.uuid4())  # FX Desk keeps one LangGraph thread for the life of this session
        self.turns, self.info = 0, {}
        self._prompt_size, self._shell_isolation = {}, []
        self._ai_token = Token("https://ai.azure.com/.default")
        self._fx_token = Token("https://cognitiveservices.azure.com/.default")
        self._client = self._session = self._log_handler = None
        self._reset()

    def _reset(self) -> None:
        self._tools, self._usage, self._permissions, self._errors = {}, [], [], []
        self._fx_calls, self._graph_log, self._answer = [], [], ""

    async def start(self) -> None:
        self.workspace.mkdir(parents=True, exist_ok=True)
        started = time.time()
        self._ai_token.get()  # the first token takes the longest; get both before the first turn
        self._fx_token.get()
        token_seconds = time.time() - started

        self._log_handler = _Collect(self)
        logging.getLogger("fxdesk.graph").addHandler(self._log_handler)
        logging.getLogger("fxdesk.graph").setLevel(logging.INFO)
        fx_graph = fxdesk.build_graph(AzureChatOpenAI(
            azure_endpoint=self.foundry + "/", azure_deployment=self.agent_model, api_version="2024-10-21",
            azure_ad_token_provider=self._fx_token.get, temperature=0))

        @define_tool(description="Ask FX Desk, the currency agent (a LangGraph graph that runs in this process). It answers with "
                                 "European Central Bank reference rates, converted amounts, the rate date and the source.")
        async def ask_fx_desk(params: AskFxDesk) -> str:
            began = time.time()
            state = await fx_graph.ainvoke({"messages": [("user", params.question)]}, config={"configurable": {"thread_id": self.thread_id}})
            reply = state["messages"][-1].content
            self._fx_calls.append({"question": params.question, "answer": reply, "ms": round((time.time() - began) * 1000),
                                   "messages_in_thread": len(state["messages"])})
            return reply

        async def bearer(_args) -> str:
            return await asyncio.to_thread(self._ai_token.get)

        started = time.time()
        self._client = CopilotClient(mode="coding-agent", runtime=runtime())
        await self._client.__aenter__()
        self._session = await self._client.create_session(
            model=self.harness_model,
            working_directory=str(self.workspace),
            system_message={"mode": "append", "content": INSTRUCTIONS},
            permissions={"on_request": self._on_permission},
            instructions={"skip_custom_instructions": True},  # no instruction files from the host
            github={"capi": {"enabled": False}},  # no GitHub-hosted models: every model call goes to the Foundry resource
            inference={"default_provider": "foundry", "providers": [
                {"name": "foundry", "type": "openai", "base_url": self.foundry + "/openai/v1/", "wire_api": "responses",
                 "bearer_token_provider": bearer}]},
            tools={"definitions": [ask_fx_desk]},
        )
        self._session.on(self._on_event)
        self.info = {
            "sdk": importlib.metadata.version("microsoft-copilot-sdk"), "foundry": self.foundry,
            "harness_model": self.harness_model, "agent_model": self.agent_model, "workspace": str(self.workspace),
            "permission_handler": "approve-all" if self.approve_all else "workspace-only",
            "host": {"platform": platform.platform(), "python": sys.version.split()[0]},
            "token_seconds": round(token_seconds, 2), "session_created_seconds": round(time.time() - started, 2),
            "fx_thread_id": self.thread_id,
        }

    def _on_permission(self, request, _invocation):
        if getattr(request, "managed_approval_required", False) is True:
            return PermissionNoResult()
        plain = describe(request)
        ok = self.approve_all or policy.allowed(plain, self.workspace)
        self._permissions.append({"kind": plain["kind"], "detail": trim(plain.get("detail") or "", 400), "decision": "approve" if ok else "reject"})
        if ok:
            return PermissionDecisionApproveOnce()
        return PermissionDecisionReject(feedback="Not allowed here. Allowed: the tool ask_fx_desk; files in the workspace folder; shell commands "
                                                 "that stay in that folder, name no web address and do not delete, download or install.")

    def _on_event(self, event) -> None:
        kind, now = getattr(event.type, "value", str(event.type)), time.time()
        if kind == "session.usage_info" and not self._prompt_size:
            self._prompt_size.update(as_dict(event.data))  # system prompt and tool definition tokens before the first model call
        if kind == "sandbox.decision":
            self._shell_isolation.append({k: str(v) for k, v in as_dict(event.data).items()})  # the runtime's own shell isolation
        match event.data:
            case ToolExecutionStartData() as d:
                self._tools[d.tool_call_id] = {"name": d.tool_name, "arguments": trim(d.arguments, 600), "start": now}
            case ToolExecutionCompleteData() as d:
                row = self._tools.setdefault(d.tool_call_id, {"name": "?", "start": now})
                row.update(success=d.success, seconds=round(now - row["start"], 2), result=trim(text_of(d.result), 1500),
                           shell=d.shell_execution is not None, error=getattr(d.error, "message", None))
            case AssistantUsageData() as d:
                took = getattr(d, "duration", None)  # the SDK reports a timedelta
                self._usage.append({"model": d.model, "input": getattr(d, "input_tokens", 0) or 0, "output": getattr(d, "output_tokens", 0) or 0,
                                    "cache_read": getattr(d, "cache_read_tokens", 0) or 0,
                                    "ms": round(took.total_seconds() * 1000) if hasattr(took, "total_seconds") else took})
            case AssistantMessageData() as d if d.content and not event.agent_id:
                self._answer = d.content
            case SessionErrorData() as d:
                self._errors.append(f"{d.error_type}: {d.message} (status {d.status_code})")

    async def turn(self, question: str) -> dict:
        self._reset()
        sent = time.time()
        try:
            await self._session.send_and_wait(question, timeout=self.timeout)
        except Exception as exc:  # a timeout or a failed model call belongs in the record of the turn
            self._errors.append(f"{type(exc).__name__}: {exc}")
        seconds = time.time() - sent
        self.turns += 1
        usage = self._usage
        return {
            "turn": self.turns, "question": question, "answer": self._answer, "errors": list(self._errors),
            "turn_seconds": round(seconds, 2), "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "tool_calls": [{k: v for k, v in row.items() if k != "start"} for row in self._tools.values()],
            "usage": {"model_calls": len(usage), "input_tokens": sum(u["input"] for u in usage),
                      "output_tokens": sum(u["output"] for u in usage), "cache_read_tokens": sum(u["cache_read"] for u in usage),
                      "per_call": list(usage)},
            "fx_desk_calls": list(self._fx_calls), "langgraph_log": list(self._graph_log), "permissions": list(self._permissions),
            "prompt_tokens_at_start": {k: self._prompt_size.get(k) for k in ("system_tokens", "tool_definitions_tokens", "conversation_tokens", "token_limit")},
            "runtime_shell_isolation": list(self._shell_isolation),
        }

    async def close(self) -> None:
        if self._log_handler is not None:
            logging.getLogger("fxdesk.graph").removeHandler(self._log_handler)
        if self._session is not None:
            await self._session.disconnect()
        if self._client is not None:
            await self._client.__aexit__(None, None, None)


class _Collect(logging.Handler):
    """Keeps the log lines of the LangGraph graph's own tools for the record of the turn."""

    def __init__(self, harness: Harness):
        super().__init__()
        self.harness = harness

    def emit(self, record: logging.LogRecord) -> None:
        self.harness._graph_log.append(record.getMessage())
