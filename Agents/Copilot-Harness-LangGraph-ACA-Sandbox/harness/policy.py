"""What the harness's permission handler approves.

Plain rules on plain values, with no Copilot SDK import, so the offline tests can run them. harness.py turns each
permission request of the SDK into the dictionary these rules read.

The harness has one tool, bash, and every command it runs goes to the sandbox. These rules are the first of two
layers: they run in the harness's process, on your machine, and decide each command before it is sent. The sandbox's
egress policy is the second layer and does not depend on them.

On one PC (harness/local_harness.py) the harness uses the runtime's built-in bash, which raises shell, file write, file
read and web address requests; decide_pc() applies the same rules to them. The runtime's own command sandbox is the
second layer there.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from urllib.parse import urlparse

# Tools of the harness besides bash that may run: none. The LangGraph agent owns the other tools; the harness gets values in the task.
TOOLS: tuple[str, ...] = ()

# Shell commands that are never approved: deleting, downloading, installing, other hosts, leaving the folder.
RISKY = re.compile(r"\b(rm|curl|wget|git|npm|pip|sudo|ssh|scp)\b|\.\./|~/", re.I)
URL = re.compile(r"\bhttps?://[^\s'\"]+", re.I)


def inside(path: str | None, root: Path | str) -> bool:
    """True when path is root or lies under it."""
    if not path:
        return False
    try:
        return Path(os.path.normcase(os.path.abspath(path))).is_relative_to(Path(os.path.normcase(os.path.abspath(str(root)))))
    except (OSError, ValueError):
        return False


def shell_request(command: str, workspace: str) -> dict:
    """A command of the bash tool as the shell request allowed() reads. The command runs in the workspace folder."""
    return {"kind": "shell", "command": command, "cwd": workspace, "paths": [], "urls": URL.findall(command or "")}


def allowed(request: dict, workspace: Path | str) -> bool:
    """Decide one permission request.

    request["kind"] is "customtool", "write", "read" or "shell"; every other kind (the runtime raises "url" for a
    web address and "mcp" for a tool of an MCP server) is refused.
    """
    kind = request.get("kind")
    if kind == "customtool":
        return request.get("tool") in TOOLS
    if kind in ("write", "read"):
        return inside(request.get("path"), workspace)
    if kind == "shell":
        command = request.get("command") or ""
        cwd = request.get("cwd")
        absolute = [p for p in request.get("paths") or [] if os.path.isabs(p)]
        return (bool(command.strip()) and not RISKY.search(command) and not request.get("urls")
                and (cwd is None or inside(cwd, workspace)) and all(inside(p, workspace) for p in absolute))
    return False


def decide_pc(request: dict, workspace: Path | str, *, approve_all: bool = False, url_hosts: tuple[str, ...] = ()) -> tuple[bool, str]:
    """(approve, rule) for a request of the runtime's built-in bash on one PC (harness/local_harness.py).

    request["kind"] is "shell", "write", "read" or "url"; request["sandbox_bypass"] is True when the runtime asks to run
    the command outside its sandbox, which is refused whatever else is approved. The runtime raises a "url" request for a
    command that names a web address, before the shell request. approve_all stands for a harness with a wrong rule: it
    approves the rest, so the sandbox is the layer that is left.
    """
    if request.get("sandbox_bypass"):
        return False, "refused: the request asked to run outside the sandbox"
    if request.get("kind") == "url":
        host = urlparse(request.get("url") or "").hostname or ""
        return approve_all or host in url_hosts, "approve-all" if approve_all else "allowed web hosts"
    if approve_all and request.get("kind") in ("shell", "write", "read"):
        return True, "approve-all"
    return allowed(request, workspace), "policy.py"
