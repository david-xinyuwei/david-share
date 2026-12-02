"""The Microsoft Copilot harness on one PC: a model served on the same PC, and the runtime's own command sandbox.

This is the harness of harness.py with its session options changed; the agent loop, the records and the permission
handler's place are the same:
- Model: an OpenAI-compatible server on this PC, here llama.cpp's llama-server on 127.0.0.1 (pc/install.sh starts it),
  reached through the SDK's bring-your-own-key provider with the Chat Completions format and no key. No model call
  leaves the PC.
- Tool: the runtime's built-in bash in place of the custom bash of harness.py. There is no sandbox of yours to send a
  command to, so the runtime runs each command on this PC, in the conversation's workspace folder.
- Sandbox: the runtime's own command sandbox (Bubblewrap on Linux), with outbound network off. tools/pc.py contain and
  verify check what a command can still reach.
- Permissions: every shell, file write, file read and web address request goes through policy.decide_pc, which applies
  the rules of policy.py. A request to run a command outside the sandbox is refused, also when every command is approved.
"""
from __future__ import annotations

import time
from pathlib import Path

from harness import REFUSED, Harness, as_dict, trim  # first: harness.py also fixes the runtime choice on Windows on Arm

from copilot import PermissionNoResult  # noqa: E402
from copilot.rpc import (PermissionDecisionApproveOnce, PermissionDecisionReject, SandboxConfig,  # noqa: E402
                         SandboxConfigUserPolicy, SandboxConfigUserPolicyNetwork)
from copilot.session_events import (PermissionRequestRead, PermissionRequestShell, PermissionRequestUrl,  # noqa: E402
                                    PermissionRequestWrite)

import policy  # noqa: E402

PROVIDER = "local"
INSTRUCTIONS = """You work for an orchestrating agent that sends you tasks.
- Do shell and file work only with your bash tool. Its commands run in your workspace folder, inside a command sandbox with no network access.
- Use only the values the task gives you. Never look up or estimate rates, prices or other data.
Answer in the language of the task."""


class _Token:
    token = "unused"
    expires_on = 4102444800


class NoCredential:
    """Harness asks its credential for a token before it starts; a model on this PC needs none."""

    def get_token(self, *_scopes, **_kwargs):
        return _Token()


class LocalHarness(Harness):
    """Harness of harness.py on a model served on this PC, with the runtime's built-in bash in the runtime's sandbox.

    base_url: the model server's OpenAI-compatible endpoint, for example http://127.0.0.1:8080/v1/.
    model: the name the server answers to (llama-server --alias).
    workspace: the folder the harness works in. Its commands run there, and the rules allow files only there.
    context, max_output: the context window of one server slot and the most tokens one answer may have.
    sandbox, allow_outbound: the runtime's command sandbox, and whether a command in it may reach other hosts.
    """

    def __init__(self, base_url: str, model: str, state_dir: Path | str, workspace: Path | str, *, context: int = 32768,
                 max_output: int = 4096, sandbox: bool = True, allow_outbound: bool = False, session_id: str | None = None,
                 resume: bool = False, approve_all: bool = False, url_hosts: tuple[str, ...] = (),
                 instructions: str = INSTRUCTIONS, timeout: float = 1800.0):
        super().__init__(base_url, model, None, Path(state_dir).resolve(), NoCredential(), session_id=session_id, resume=resume,
                         approve_all=approve_all, instructions=instructions, url_hosts=url_hosts, timeout=timeout)
        self.base_url = base_url.rstrip("/") + "/"
        self.cwd = Path(workspace).resolve()  # the runtime needs an absolute working folder
        self.workspace = str(self.cwd)
        self.context, self.max_output = context, max_output
        self.sandbox_on, self.allow_outbound = sandbox, allow_outbound

    def _options(self) -> dict:
        sandbox = SandboxConfig(enabled=self.sandbox_on, user_policy=SandboxConfigUserPolicy(
            network=SandboxConfigUserPolicyNetwork(allow_outbound=self.allow_outbound)))
        return dict(
            model=f"{PROVIDER}/{self.model}",
            working_directory=self.workspace,
            system_message={"mode": "append", "content": self.instructions},
            permissions={"on_request": self._on_permission, "sandbox": sandbox},
            instructions={"skip_custom_instructions": True},  # no instruction files from this machine
            github={"capi": {"enabled": False}},  # no GitHub-hosted models: every model call goes to the server on this PC
            inference={"default_provider": PROVIDER,
                       "models": [{"id": self.model, "provider": PROVIDER, "wire_model": self.model,
                                   "max_context_window_tokens": self.context, "max_prompt_tokens": self.context - self.max_output,
                                   "max_output_tokens": self.max_output}],
                       "providers": [{"name": PROVIDER, "type": "openai", "base_url": self.base_url, "wire_api": "completions",
                                      "api_key": "local-no-key"}]},
            tools={"available_tools": ["builtin:bash"]},
        )

    async def _start(self) -> None:
        await super()._start()
        self.info.update(foundry=None, available_tools=["builtin:bash"],
                         provider={"name": PROVIDER, "type": "openai", "base_url": self.base_url, "wire_api": "completions"},
                         sandbox={"enabled": self.sandbox_on, "allow_outbound": self.allow_outbound},
                         permission_rules="approve-all (a sandbox bypass is still refused)" if self.approve_all else "harness/policy.py")

    def _on_event(self, event) -> None:
        super()._on_event(event)
        kind = getattr(event.type, "value", str(event.type))
        if kind.startswith("permission."):  # how the runtime settled each request, also those it never sent to the handler
            self._events.append({"t": round(time.time() - self._t0, 2), "kind": kind, "data": trim(as_dict(event.data), 600)})

    def _on_permission(self, request, invocation):
        if getattr(request, "managed_approval_required", False) is True:
            return PermissionNoResult()
        if not isinstance(request, (PermissionRequestShell, PermissionRequestWrite, PermissionRequestRead, PermissionRequestUrl)):
            return super()._on_permission(request, invocation)  # custom tools, MCP and the rest: the rules of harness.py
        row = {"kind": type(request).__name__.replace("PermissionRequest", "").lower(), "tool_call_id": request.tool_call_id}
        if isinstance(request, PermissionRequestUrl):
            ask = {"kind": "url", "url": request.url}
            row.update(url=request.url)
        elif isinstance(request, PermissionRequestShell):
            urls = [u.url for u in request.possible_urls or []]
            ask = {"kind": "shell", "command": request.full_command_text, "cwd": request.resolved_working_directory or self.workspace,
                   "paths": list(request.possible_paths or []), "urls": urls,
                   "sandbox_bypass": bool(getattr(request, "request_sandbox_bypass", False))}
            row.update(tool="bash", command=trim(request.full_command_text or "", 300), paths=ask["paths"], urls=urls,
                       cwd=request.resolved_working_directory, write_redirection=request.has_write_file_redirection)
        elif isinstance(request, PermissionRequestWrite):
            path = str(request.resolved_path or Path(self.workspace, request.file_name))
            ask, row["path"] = {"kind": "write", "path": path}, path
        else:
            path = str(request.resolved_path or request.path)
            ask, row["path"] = {"kind": "read", "path": path}, path
        ok, row["rule"] = policy.decide_pc(ask, self.workspace, approve_all=self.approve_all, url_hosts=tuple(self.url_hosts))
        row["decision"] = "approve" if ok else "reject"
        self._permissions.append(row)
        return PermissionDecisionApproveOnce() if ok else PermissionDecisionReject(feedback=REFUSED)
