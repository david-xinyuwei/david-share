"""What the harness's permission handler approves.

Plain rules on plain values, with no Copilot SDK import, so the offline tests can run them. harness.py turns each
permission request of the SDK into the dictionary these rules read.

This is the first of two layers. It runs inside the agent process and only sees the requests the runtime raises;
the sandbox's egress policy is the second layer and does not depend on it.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

# Custom tools the agent may call.
TOOLS = ("ask_fx_desk",)

# Shell commands that are never approved, wherever they run: deleting, downloading, installing, other hosts, leaving the folder.
RISKY = re.compile(r"\b(rm|curl|wget|git|npm|pip|sudo|ssh|scp)\b|\.\./|~/", re.I)


def inside(path: str | None, root: Path | str) -> bool:
    """True when path is root or lies under it."""
    if not path:
        return False
    try:
        return Path(os.path.normcase(os.path.abspath(path))).is_relative_to(Path(os.path.normcase(os.path.abspath(str(root)))))
    except (OSError, ValueError):
        return False


def allowed(request: dict, workspace: Path | str) -> bool:
    """Decide one permission request.

    request["kind"] is "customtool", "write", "read" or "shell"; every other kind (the runtime raises "url" for a
    command that names a web address) is refused.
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
        return (not RISKY.search(command) and not request.get("urls")
                and (cwd is None or inside(cwd, workspace)) and all(inside(p, workspace) for p in absolute))
    return False
