"""What the harness's permission handler approves.

Plain rules on plain values, with no Copilot SDK import, so the offline tests can run them. harness.py turns each
permission request of the SDK into the dictionary these rules read.

The harness has one tool, bash, and every command it runs goes to the sandbox. These rules are the first of two
layers: they run in the harness's process, on your machine, and decide each command before it is sent. The sandbox's
egress policy is the second layer and does not depend on them.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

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
